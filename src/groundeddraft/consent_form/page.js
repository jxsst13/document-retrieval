// The consent form part of the page. web/routes.py puts it into web/page.html, whose helpers and variables it uses.

let form = null, place = 0, focus = null, editing = null, hints = false, chain = Promise.resolve(), sending = null;
// place: the section on show, -1 on other screens. focus: the key of the point or statement to look at. editing: the id of the statement in an editor.
// chain: the saves, one after the other. sending: the one that was asked for last

const url = path => `/api/documents/${doc.id}/consent${path}`, template = () => options.templates.find(t => t.id == form.template);
const is_open = p => p.must_fix !== false && !p.accepted, count = s => s.problems.filter(is_open).length + s.undecided.length, is_ready = s => s.approved && !count(s);
const left = () => form.sections.reduce((n, s) => n + count(s), 0), approved = () => form.sections.filter(is_ready).length;
const used = () => { const there = new Set(form.sections.flatMap(s => s.items).filter(i => i.type == 'text').flatMap(i => i.paragraphs.flat()).map(p => p.field)); return template().fields.filter(f => f.always || there.has(f.id)) };
const heading = t => t == t.toUpperCase() ? (t[0] + t.slice(1).toLowerCase()).replace(/\b(nih|irb|fda|hipaa|dna)\b/g, x => x.toUpperCase()) : t;
const upper = t => t[0].toUpperCase() + t.slice(1);

async function consent([part, field], current) {
  place = -1; editing = null;
  if (job?.kind == 'draft' && job.doc == doc.id) return drafting();
  if (!form) {
    try { const saved = await call(url('')); if (!current()) return; form = saved.id ? saved : null } catch (e) { return say(e.message, true) }
  }
  if (!form || part == 'new') return fresh();
  if (!template()) { head('form'); return show(make('div', {className: 'narrow'}, 'The template of this draft is not in the templates folder any more.')) }
  if (part == 'site') return site(field);
  if (part == 'done' && approved() == form.sections.length) return done();
  place = form.sections.findIndex(s => s.id == part);
  if (place < 0) return whole();
  head('form', saved(), menu());
  show(make('div', {className: 'cols'}, rail(), make('div', {id: 'section'}), make('aside', {id: 'source', ariaLabel: 'What the protocol says'})));
  section(); look();
}

// --- drafting ---

function fresh() {
  head('form');
  let was = {}; try { was = JSON.parse(localStorage.getItem('reader ' + doc.id)) || {} } catch {}        // after a run that failed, the same words go on from its saved steps
  const kind = make('select', {id: 'template'}, options.templates.map(t => make('option', {value: t.id, textContent: t.name, selected: t.id == was.template})));
  const group = make('textarea', {id: 'group', rows: 1, value: was.group || '', maxLength: 2000, placeholder: 'Leave empty and the app reads it from the protocol'});
  show(make('div', {className: 'narrow small'}, make('h1', {textContent: 'Draft a consent form'}), make('p', {className: 'soft', style: 'margin:8px 0 24px', textContent: 'The app reads the whole protocol, writes every section and checks it against the protocol.'}),
    form ? make('div', {className: 'note', style: 'margin-bottom:22px', textContent: 'There is a draft already. A new one starts from the beginning, and your edits are not in it. The old draft stays in the workspace folder, but the app shows only the newest.'}) : null,
    make('label', {className: 'field'}, 'Template', kind), make('label', {className: 'field', style: 'margin:18px 0 24px'}, 'Who is the form for? (optional)', group),
    make('p', {className: 'soft', style: 'margin-bottom:24px', textContent: 'It takes from several minutes to 40 or more, depending on the models and their limits, and the AI models cost money. Five test forms cost $0.26 to $1.03 each. Yours depends on the models in settings.toml and the length of the protocol.'}),
    row(button(form ? 'Draft again' : 'Start drafting', () => draft(kind.value, group.value.trim()), 'main busy'), button('Cancel', () => form ? go(doc.id, 'form') : go()))));
  busy();
}

const steps = text => {                          // the app's words for its progress -> [step, share of the work done in it]
  const of = text.match(/(\d+) of (\d+)/), share = of ? of[1] / of[2] : 0;
  return /^Writing and checking/.test(text) ? [2, share] : /^Finding passages for section/.test(text) ? [1, share] : [0, 0];
};
function drafting() {
  head('form'); show(make('div', {className: 'narrow small', id: 'progress'})); progress();
}
function progress() {
  const box = $('progress'); if (!box || !job) return;
  const [step, share] = steps(job.progress), of = job.progress.match(/\d+ of \d+/)?.[0] || '';
  box.replaceChildren(make('h1', {textContent: 'Drafting the consent form'}), make('p', {className: 'soft', style: 'margin:8px 0 24px', textContent: 'This takes from several minutes to 40 or more, depending on the models and their limits. Finished steps are saved, so if it stops, draft again and it goes on from there.'}),
    bar([.03, .05 + .35 * share, .4 + .6 * share][step]),
    make('div', {style: 'margin:22px 0'}, ['Read who the form is for', 'Find the passages for every section', 'Write and check the sections'].map((t, n) => make('div', {className: 'row ends', style: `padding:12px 0;border-bottom:1px solid var(--line);font-size:16px;${n == step ? 'font-weight:600' : n > step ? 'color:var(--soft)' : ''}`},
      make('span', {}, make('span', {className: 'ok', style: 'display:inline-block;width:28px', textContent: n < step ? '✓' : n == step ? '●' : ''}), t), make('span', {className: 'soft', textContent: n == step && n ? of : ''})))),
    soft([`${Math.floor(job.seconds / 60)} min ${job.seconds % 60} s`, money(job.cost)].filter(Boolean).join(', ')));
}

async function draft(template, group) {
  const id = doc.id;
  localStorage.setItem('reader ' + id, JSON.stringify({template, group}));
  const result = work('draft', () => call(`/api/documents/${id}/consent/draft`, {template, group, ...wish()}), progress);
  if (job?.kind == 'draft') drafting();
  drafted(id, await result);
}
function drafted(id, result) {
  if (doc?.id == id) form = result?.sections ? result : null;         // null: an older draft is read from the app again
  if (at()[0] == id && at()[1] == 'form') go(id, 'form');
  else if (result) say('The consent form is drafted.');
}
async function resume() {                        // a draft that was running when the page was reloaded
  let was; try { was = JSON.parse(sessionStorage.getItem('drafting')) } catch {}
  if (!was) return;
  const result = work('draft', async () => ({job: was.number}), progress, was.doc);
  if (at()[0] == was.doc) route();
  drafted(was.doc, await result);
}

// --- what stands around every screen of the form ---

function rail() {
  const n = left(), filled = used().filter(f => form.fields[f.id]).length, [, , now] = at();
  const entry = (to, text, mark) => { const b = button('', () => { focus = null; go(doc.id, 'form', ...to) }); b.append(make('span', {textContent: text}), mark || ''); if ((now || '') == (to[0] || '')) b.setAttribute('aria-current', 'page'); return b };
  return make('nav', {id: 'rail', ariaLabel: 'Sections of the form', style: 'display:block'}, make('div', {className: 'sum'}, make('b', {textContent: n ? `${plural(n, 'point')} left` : 'No points left'}), soft(`${approved()} of ${form.sections.length} sections approved`), bar(approved() / form.sections.length)),
    entry([], 'Whole form'), template().fields.length ? entry(['site'], 'Site details', make('span', {className: 'soft', textContent: filled == used().length ? '✓' : `${filled} of ${used().length}`})) : null, make('hr'),
    form.sections.map(s => entry([s.id], s.label, count(s) ? make('span', {className: 'count', textContent: count(s), title: plural(count(s), 'point') + ' to settle'}) : is_ready(s) ? make('span', {className: 'ok', textContent: '✓', title: 'Approved'}) : '')));
}
function refresh() { if ($('rail')) { const y = $('rail').scrollTop; $('rail').replaceWith(rail()); $('rail').scrollTop = y } if ($('menu')) $('menu').replaceWith(menu()) }
const saved = () => make('span', {id: 'saved', className: 'soft', textContent: '✓ All changes saved', style: 'white-space:nowrap'});
const saving = text => { if ($('saved')) $('saved').textContent = text };

function menu() {
  const all = approved() == form.sections.length, item = (title, text, onclick, disabled) => { const b = button('', () => { $('menu').open = false; onclick() }, '', {disabled}); b.append(make('b', {textContent: title}), soft(text)); return b };
  return make('details', {id: 'menu', onkeydown: e => { if (e.key == 'Escape') { $('menu').open = false; $('menu').firstChild.focus() } }}, make('summary', {className: 'button', textContent: 'Download Word ▾'}), make('div', {},
    item('Review copy', 'With the protocol\'s words and the open notes as Word comments', () => word('review')),
    item('Clean copy', all ? 'The form without comments' : 'Ready when every section is approved', () => word('clean'), !all), item('Draft again…', 'Starts a new draft', () => go(doc.id, 'form', 'new'))));
}
addEventListener('click', e => { if ($('menu')?.open && !$('menu').contains(e.target)) $('menu').open = false });

async function word(copy) { if (await commit()) make('a', {href: url(`/word?copy=${copy}`), download: ''}).click() }

// --- saving. An edit is sent as soon as the person leaves it, and when they leave the page ---

function unsaved() {                             // what is on the page and not saved yet. -> {path, body} or null
  if (!form) return null;
  if ($('site')) {
    const fields = {};
    for (const b of document.querySelectorAll('#site textarea')) if (b.value.trim() != (form.fields[b.dataset.field] || '')) fields[b.dataset.field] = b.value.trim();
    return Object.keys(fields).length ? {path: '/fields', body: {fields}} : null;
  }
  const s = form.sections.find(s => s.id == $('section')?.dataset.of), texts = {}, answers = {}, added = {};        // the section on the page, also while another is about to be shown
  if (!s) return null;
  for (const b of document.querySelectorAll('#section [data-blank]')) if (b.value.trim() != s.missing.find(m => m.rule == b.dataset.blank)?.answer) answers[b.dataset.blank] = b.value.trim();
  for (const b of document.querySelectorAll('#section [data-part]')) if (!s.statements.some(t => t.block == b.dataset.part) && b.value.trim() && b.value.trim() != written(s, b.dataset.part).stem) added[b.dataset.part] = b.value.trim();
  if (editing && $('edit')) {
    const text = $('edit').value.trim().replace(/\s+/g, ' '), was = s.statements.find(t => t.id == editing);
    if (text && was && text != was.text) texts[editing] = text;          // an empty box changes nothing: there is a button to delete
  }
  return Object.keys(texts).length + Object.keys(answers).length + Object.keys(added).length ? {path: '/' + s.id, body: {texts, answers, added}} : null;
}

/* Saves what is open. The editor closes only when its text has arrived, and not if the person typed on meanwhile. -> whether all is saved */
async function commit() {
  const change = unsaved(), id = editing, box = $('edit'), text = box?.value, key = JSON.stringify([doc?.id, change]);
  if (change && sending?.key != key) { const mine = sending = {key, saved: send(change)}; mine.saved.then(() => { if (sending == mine) sending = null }) }
  const ok = change ? await sending.saved : (await chain, true);
  if (ok && editing == id && (!box || box.value == text)) editing = null;
  return ok;
}
function send({path, body}) {                    // one after the other. -> whether it was saved
  const id = doc.id, mine = form;
  const saved = chain.then(async () => {
    saving('Saving…');
    try {
      const n = mine.sections.findIndex(s => '/' + s.id == path), changed = body.texts || body.answers || body.added || body.choices;
      const reply = await call(`/api/documents/${id}/consent${path}`, n < 0 ? {draft: mine.id, ...body} : {draft: mine.id, approved: changed ? false : mine.sections[n].approved, ...body}, 'PUT');
      if (n < 0) { mine.fields = reply.fields; mine.sections = reply.sections } else mine.sections[n] = reply;
      saving('✓ All changes saved'); if ($('status').textContent.startsWith('Not saved')) say(''); return true;
    } catch (e) {
      saving('Not saved'); say(`Not saved. ${e.message}`, true); return false;
    }
  });
  chain = saved; return saved;
}
const change = async body => await commit() && await send({path: '/' + form.sections[place].id, body});
// The timeout lets the focus arrive at its next place, which section() then keeps
async function leave() { if (await commit()) { await new Promise(r => setTimeout(r)); await released(); refresh(); if (!editing) section() } }

// --- the points to settle: notes of the checker and choices between texts, in the order of the form ---

const shown = s => new Set(s.items.filter(i => i.type == 'written').flatMap(i => s.statements.filter(t => t.block == i.block)).map(t => t.id));
const key_of = p => `note ${p.statement || ''} ${p.text}`;
function points() {
  return form.sections.flatMap((s, n) => {
    const there = shown(s), notes = s.problems.filter(is_open), near = id => notes.filter(p => p.near == id).map(key_of);
    return [...notes.filter(p => !there.has(p.near)).map(key_of), ...s.items.flatMap(i => i.type == 'choice' ? s.undecided.includes(i.block) ? ['choice ' + i.block] : [] : i.type == 'written' ? s.statements.filter(t => t.block == i.block).flatMap(t => near(t.id)) : [])].map(key => ({n, key}));
  });
}
const same = (a, b) => a.n == b.n && a.key == b.key;
function open_point(p) {
  focus = p.key;
  if (p.n == place && $('section')) { refresh(); section(); look() } else go(doc.id, 'form', form.sections[p.n].id);
}
async function step(by) {                        // to the point before or after this one, in any section
  await commit();
  const all = points(), i = all.findIndex(p => same(p, {n: place, key: focus})), from = all.filter(p => p.n < place).length;
  if (all.length) open_point(all[((i >= 0 ? i + by : by > 0 ? from : from - 1) + all.length) % all.length]);
}
async function settle(key, save) {               // save() settles the point. Then the next one opens, first a new one that this brought up
  const before = points(), i = before.findIndex(p => same(p, {n: place, key}));
  if (!await save()) return;
  say('');
  const now = points(), next = now.find(p => p.n == place && !before.some(b => same(b, p))) || [...before.slice(i + 1), ...before.slice(0, Math.max(i, 0))].find(b => now.some(p => same(p, b)));
  if (next && i >= 0) return open_point(next);
  focus = null; refresh(); section();
}

/* Scrolls to the point or statement in focus and shows its source. */
function look() {
  const s = form.sections[place], target = [...document.querySelectorAll('#section [data-key]')].find(e => e.dataset.key == focus);
  if (target) { target.scrollIntoView({block: 'center'}); (target.querySelector('button:not(.ref)') || target).focus({preventScroll: true}) } else $('section').scrollTop = 0;
  const note = s.problems.find(p => key_of(p) == focus), choice = s.items.find(i => 'choice ' + i.block == focus), statement = s.statements.find(t => t.id == (note?.near || focus)) || s.statements[0];
  const keys = [note?.sentence, ...(note?.where || []), ...(choice?.cites || [])].filter(k => /^P/.test(k || ''));
  const from = (keys.length || choice ? keys : statement?.cites || []).map(k => k.split('.')[0]).filter(k => s.passages[k]), first = s.passages[from[0]]?.page;
  wanted++;
  from.length ? source(s.passages, [...new Set(from.filter(k => s.passages[k].page == first))]) : $('source').replaceChildren(make('h2', {textContent: 'In the document'}), make('p', {className: 'soft', style: 'margin-top:8px', textContent: choice ? 'The protocol does not settle this.' : 'This text does not come from the protocol.'}));
}

// --- the whole form, as one document ---

function whole() {
  focus = null;
  const n = left(), todo = form.sections.find(s => !is_ready(s)), to = (s, key) => () => { focus = key; go(doc.id, 'form', s.id) };
  const line = (text, tag, open) => { const e = make('div', {className: 'line go' + (tag ? ' open' : ''), onclick: e => { if (!e.target.closest('button')) open() }}, make('div', {}, text), tag ? button(tag, open, 'link tag') : ''); return e };
  const part = s => {
    const there = shown(s), notes = s.problems.filter(is_open); let group = '';
    const inside = i => i.type == 'choice' ? s.undecided.includes(i.block) ? [line([i.ask + ' ', make('b', {textContent: i.options.find(o => o.id == i.option)?.label || ''})], i.option ? 'Confirm' : 'Choose', to(s, 'choice ' + i.block))] : []
      : i.type == 'text' ? i.paragraphs.map(parts => make('div', {className: 'line'}, make('div', {}, i.style == 'bullets' ? '• ' : '', parts.map(fill))))
      : s.statements.filter(t => t.block == i.block).flatMap(t => { const p = notes.find(p => p.near == t.id), title = t.group != group && t.group; group = t.group; return [title ? make('h3', {textContent: upper(title)}) : null, line(t.text, p ? 'Check' : '', to(s, p ? key_of(p) : t.id))] });
    return make('section', {}, make('div', {className: 'row ends', style: 'flex-wrap:nowrap;align-items:baseline;margin-bottom:8px'}, make('h2', {textContent: heading(s.heading)}), button(is_ready(s) ? 'Approved ✓' : 'Open section ›', to(s, null), 'link', {style: 'flex:none;font-size:14px'})),
      notes.filter(p => !there.has(p.near)).map(p => line([make('b', {textContent: 'Note: '}), make('i', {}, p.block && written(s, p.block) ? 'A part has no text yet.' : named(p.text, s))], p.kind == 'empty' ? 'Write' : 'Check', to(s, key_of(p)))),
      s.items.flatMap(i => { const kids = inside(i); return i.heading && kids.length ? [make('h3', {textContent: i.heading}), ...kids] : kids }),
      s.missing.map(m => m.answer ? line(m.answer, '', to(s, null)) : make('div', {className: 'line'}, make('div', {}, button(`[${blank(s, m)}]`, to(s, 'blank ' + m.rule), 'blank')))));
  };
  const lead = n ? [[`${plural(n, 'point')} to settle.`, ' Read the form here, or click any text to open its section.'], button(`Start with the ${plural(n, 'point')}`, () => open_point(points()[0]), 'main')]
    : todo ? [['No points left.', ' Read each section once more and approve it.'], button('Approve the sections', to(todo, null), 'main')] : [['Every section is approved.', ''], button('Download', () => go(doc.id, 'form', 'done'), 'main')];
  head('form', saved(), menu());
  show(make('div', {className: 'cols two'}, rail(), make('div', {id: 'desk'}, make('div', {id: 'lead', className: 'row ends'}, make('span', {}, make('b', {textContent: lead[0][0]}), make('span', {className: 'soft', textContent: lead[0][1]})), lead[1]),
    make('article', {id: 'paper'}, soft('Consent form'), make('h1', {style: 'font-size:23px', textContent: form.title || 'No study title found'}), make('p', {className: 'soft', style: 'margin-top:6px', textContent: 'For ' + form.group}), form.sections.map(part)))));
}

const blank = (s, m) => template().sections.find(x => x.id == s.id).blanks[m.rule];
const fill = p => p.field ? button(p.value || `[${p.label}]`, () => go(doc.id, 'form', 'site', p.field), 'blank' + (p.value ? ' filled' : ''), {title: 'Change it under Site details'}) : p.text;

function named(text, s) {                        // the keys that code and models use (S25, P12.3) as words a person can follow
  return text.split(/\b([SP]\d+(?:\.\d+)?)\b/).map((part, n) => {
    const other = n % 2 && s.statements.find(t => t.id == part), passage = n % 2 && s.passages[part.split('.')[0]];
    return other ? `“${other.text.split(/\s+/).slice(0, 8).join(' ')} …”` + (other.group ? ` under “${other.group}”` : '') : passage?.page ? `page ${passage.page}` : part;
  });
}

// --- one section ---

const written = (s, block) => s.items.find(i => i.type == 'written' && i.block == block);
let drawing = false;                             // while a section is drawn again, the boxes it takes away are not left by the person
function section() {
  const box = $('section'), s = form?.sections[place];
  if (!box || !s) return;
  const y = box.scrollTop, held = box.contains(document.activeElement) && document.activeElement, own = e => e.dataset.blank ? 'blank ' + e.dataset.blank : e.dataset.part && 'part ' + e.dataset.part, typed = held && own(held) && [held.value, held.selectionStart, held.selectionEnd], was = held && [held.closest('[data-key]')?.dataset.key, held.textContent], there = shown(s), open = count(s), small = s.problems.filter(p => p.must_fix === false && !p.accepted);
  const cites = keys => make('div', {className: 'refs'}, refs(s.passages, keys.map(k => k.split('.')[0]), ks => source(s.passages, ks)));
  const keyed = (e, key) => { e.dataset.key = key; if (key == focus) e.classList.add('at'); return e };
  const about = p => [make('b', {}, named(p.statement ? p.text.replace(/^This (statement )?(?=says|does)/, 'The statement above ') : p.text, s)), p.points?.length ? make('ul', {}, p.points.map(t => make('li', {}, named(t, s)))) : null, p.detail ? soft(named(p.detail, s)) : null, p.pages ? soft(`See ${p.pages}.`) : null];
  const missing = p => {                         // a part without text: the person can write it here
    const i = written(s, p.block), t = make('textarea', {value: i.stem ? i.stem + ' ' : '', rows: 3, maxLength: 5000, ariaLabel: 'Text of this part', style: 'width:100%;margin-top:10px', onblur: () => { if (!drawing && document.hasFocus()) leave() }});
    t.dataset.part = p.block;
    return keyed(make('div', {className: 'note'}, make('b', {textContent: 'This part has no text yet' + (i.heading ? `: ${i.heading}` : '.')}), soft('What belongs here: ' + i.write.replace(/[^.]*`[^.]*\./g, '')), t,
      row(button('Save the text', () => settle(key_of(p), async () => unsaved() ? commit() : (say('Write the text first, or leave this part out.', true), false)), 'main', {onpointerdown: e => e.preventDefault(), onmousedown: e => e.preventDefault()}), button('Leave it out', () => settle(key_of(p), () => change({accepted: [[p.statement, p.text]]}))))), key_of(p));
  };
  const note = (p, t) => is_open(p) && p.block && written(s, p.block) ? missing(p) : p.must_fix === false ? hints ? make('div', {className: 'note done'}, named(p.text, s)) : null
    : p.accepted ? make('div', {className: 'note done'}, 'Kept as it is: ', named(p.text, s))
    : keyed(make('div', {className: 'note'}, about(p), row(t && editing != t.id ? button('Edit the sentence', () => edit(t.id), 'main') : null,
        button(t && p.statement ? 'Keep it as it is' : 'Mark as settled', () => settle(key_of(p), () => change({accepted: [[p.statement, p.text]]}))))), key_of(p));
  let group = '';
  const statement = t => {
    const title = t.group != group && t.group, own = s.problems.filter(p => p.near == t.id), due = own.filter(is_open); group = t.group;
    const text = editing == t.id ? editor(t, due) : make('div', {}, button(t.text, () => edit(t.id), 'say', {title: 'Click to change this text'}), t.edited ? soft('Changed by you') : null);
    return [title ? make('h3', {textContent: upper(title)}) : null, keyed(make('div', {className: 'st' + (due.length && editing != t.id ? ' open' : '')}, text, editing == t.id ? null : cites(t.cites)), t.id), own.map(p => note(p, t))];
  };
  const choice = i => {
    const due = s.undecided.includes(i.block), key = 'choice ' + i.block;
    if (!due && focus != key) return [make('div', {className: 'note done row ends'}, make('span', {style: 'flex:1'}, i.ask + ' ', make('b', {textContent: i.options.find(o => o.id == i.option)?.label})), button('Change', () => { focus = key; section() }, 'link'))];
    return [keyed(make('div', {className: 'note'}, make('div', {className: 'row ends', style: 'margin:0;flex-wrap:nowrap;align-items:start'}, make('b', {textContent: i.ask}), cites(i.cites)),
      due ? soft(i.option ? 'The app’s answer is in green. Click it to confirm, or click another.' : 'The protocol does not settle this. Please choose.') : null,
      row(i.options.map(o => button(o.label, () => settle(key, () => change({choices: {[i.block]: o.id}})), o.id == i.option ? 'main' : '')))), key)];
  };
  const fixed = i => [make('div', {className: 'fixed', title: 'The template’s own words. They cannot be changed here'}, i.paragraphs.map(parts => make('p', {}, i.style == 'bullets' ? '• ' : '', parts.map(fill))))];
  const inside = i => i.type == 'choice' ? choice(i) : i.type == 'text' ? fixed(i) : [...(i.review && s.statements.some(t => t.block == i.block) ? [make('div', {className: 'note done', textContent: `Reminder: ${i.review}`})] : []), ...s.statements.filter(t => t.block == i.block).flatMap(statement)];
  const next = [...form.sections.slice(place + 1), ...form.sections.slice(0, place)].find(x => !is_ready(x)), after = form.sections[place + 1];
  drawing = true; box.dataset.of = s.id;
  box.replaceChildren(make('div', {className: 'pad'},
    make('div', {className: 'row ends', style: 'margin-bottom:14px'}, soft(s.label), left() ? row(button('‹ Previous point', () => step(-1), 'link'), button('Next point ›', () => step(1), 'link')) : ''),
    make('h1', {textContent: heading(s.heading)}),
    s.grade ? make('p', {className: 'soft', style: 'margin:6px 0 14px'}, `Reading level: grade ${s.grade}, the aim is ${form.reading_grade}. `, small.length ? button(hints ? 'Hide the suggestions' : `Show ${plural(small.length, 'suggestion')}`, async () => { await commit(); hints = !hints; section() }, 'link') : '') : '',
    s.warnings.map(w => make('p', {className: 'error', textContent: w})), s.problems.filter(p => !there.has(p.near)).map(p => note(p)),
    s.items.flatMap(i => { const kids = inside(i); return i.heading && kids.length ? [make('h2', {textContent: i.heading, style: 'margin:20px 0 6px'}), ...kids] : kids }),
    s.missing.length ? make('h2', {textContent: 'Not in the protocol, for you to fill in', style: 'margin:22px 0 8px'}) : null,
    s.missing.map(m => { const t = make('textarea', {value: m.answer, rows: 2, placeholder: 'Stays a marked blank if empty', onblur: () => { if (!drawing && document.hasFocus()) leave() }}); t.dataset.blank = m.rule; return keyed(make('label', {className: 'field', style: 'margin-bottom:12px'}, upper(blank(s, m)), t), 'blank ' + m.rule) })),
    make('div', {id: 'foot', className: 'row ends'},
      make('span', {className: 'soft'}, open ? `${plural(open, 'point')} to settle in this section.` : is_ready(s) ? 'Approved ✓ ' : s.unchecked ? 'Changed since the last check. ' : 'No points left in this section.',
        is_ready(s) ? button('Undo', async () => { if (await change({approved: false})) { refresh(); section() } }, 'link') : '', s.statements.length && s.unchecked ? button('Check again', check, 'link busy', {title: 'Runs the checks on your edits. This asks the AI models.'}) : ''),
      open ? button('Next point', () => step(1), 'main') : is_ready(s) ? button(next ? 'Next section' : 'Finish', () => { focus = null; go(doc.id, 'form', next ? (after || next).id : 'done') }, 'main')
        : button(next ? `Approve and go to ${next.label}` : 'Approve and finish', async () => { if (await change({approved: true})) { focus = null; go(doc.id, 'form', next ? next.id : 'done') } }, 'main')));
  drawing = false;
  busy();
  box.scrollTop = y;
  if (typed) { const e = [...box.querySelectorAll('textarea')].find(e => own(e) == own(held)); if (e) { e.value = typed[0]; e.focus({preventScroll: true}); e.setSelectionRange(typed[1], typed[2]) } }
  else if (held) [...box.querySelectorAll('button')].find(b => b.textContent == was[1] && b.closest('[data-key]')?.dataset.key == was[0])?.focus({preventScroll: true});        // the keyboard stays where it was
}

async function edit(id) {
  if (!await commit()) return;
  const s = form.sections[place], t = s.statements.find(t => t.id == id);
  if (!t) return section();
  const compared = [...document.querySelectorAll('#section .st')].find(e => e.dataset.key == id)?.querySelector('.ref.on');       // a page the person opened stays
  editing = id; section();
  const first = t.cites.map(k => k.split('.')[0]).filter(k => s.passages[k]);
  if (first.length && !compared && !s.problems.some(p => p.near == id && key_of(p) == focus)) source(s.passages, first.filter(k => s.passages[k].page == s.passages[first[0]].page));
  $('edit').focus({preventScroll: true});
}

function editor(t, due) {
  const press = (text, onclick, className) => button(text, onclick, className, {onpointerdown: e => e.preventDefault(), onmousedown: e => e.preventDefault()});       // keeps the cursor in the box until the click
  const key = due.length ? key_of(due[0]) : null, save = () => key ? settle(key, async () => {
    const changed = $('edit').value.trim() != t.text, ok = await commit();
    return ok && changed && !due[0].statement ? change({accepted: [[null, due[0].text]]}) : ok;           // a note on the section does not go with the old text
  }) : commit().then(ok => { if (ok) { refresh(); section() } });
  const cancel = () => { editing = null; section(); [...document.querySelectorAll('#section .say')].find(e => e.closest('[data-key]').dataset.key == t.id)?.focus({preventScroll: true}) };
  const box = make('div', {className: 'edit'}, make('textarea', {id: 'edit', value: t.text, rows: Math.ceil(t.text.length / 62), maxLength: 5000, ariaLabel: 'Text of the form',
      onkeydown: e => { if (e.key == 'Escape') cancel(); if (e.key == 'Enter') { e.preventDefault(); save() } }}),
    row(press(key ? 'Save and go on' : 'Save', save, 'main'), press('Cancel', cancel),
      press('Delete this text', () => { const remove = async () => { const ok = await send({path: '/' + form.sections[place].id, body: {texts: {[t.id]: ''}}}); if (ok) editing = null; return ok }; key ? settle(key, remove) : remove().then(ok => { if (ok) { refresh(); section() } }) }, 'link')));
  box.addEventListener('focusout', e => { if (editing && document.hasFocus() && !box.contains(e.relatedTarget)) leave() });
  return box;
}

async function check() {
  if (!await commit()) return;
  const n = place, mine = form, id = doc.id, s = await work('check', () => call(`/api/documents/${id}/consent/${mine.sections[n].id}/check`, {draft: mine.id, ...wish()}), j => say(`Checking this section (${j.seconds} s). ${money(j.cost)}`));
  if (!s) return;
  mine.sections[n] = s;
  const found = s.problems.filter(is_open).length;
  say(found ? `Checked ${s.label}: ${plural(found, 'note')}.` : `Checked ${s.label}: nothing to fix.`);
  if (form == mine) refresh();
  if (form == mine && place == n && !editing) section();                // an open editor is not disturbed
}

// --- facts of the site, and the end ---

function site(field) {
  const groups = Map.groupBy(used(), f => f.group), grow = text => text[0].toUpperCase() + text.slice(1);
  head('form', saved(), menu());
  show(make('div', {className: 'cols two'}, rail(), make('div', {id: 'site', className: 'pad'}, make('h1', {textContent: 'Site details'}),
    make('p', {className: 'soft', style: 'margin:6px 0 4px', textContent: 'Only the facts that this form uses. Type each one once and it fills in everywhere. What you leave empty stays a marked blank in the Word file.'}),
    [...groups].map(([name, fields]) => [make('h2', {textContent: name || 'Other details', style: 'margin:22px 0 10px'}), make('div', {className: 'grid'}, fields.map(f => { const t = make('textarea', {value: form.fields[f.id] || '', rows: 1, maxLength: 5000, onchange: async () => { if (await commit()) { await released(); refresh() } }}); t.dataset.field = f.id; return make('label', {className: 'field'}, grow(f.label), t) }))]),
    make('div', {style: 'margin:28px 0'}, button('Back to the form', () => go(doc.id, 'form'), 'main')))));
  const box = field && document.querySelector(`[data-field="${CSS.escape(field)}"]`);
  if (box) { box.focus(); box.scrollIntoView({block: 'center'}) }
}

function done() {
  const facts = used().filter(f => !form.fields[f.id]).length, open = form.sections.filter(s => s.missing.some(m => !m.answer)), inside = open.flatMap(s => s.missing).filter(m => !m.answer).length;
  const copy = (title, text, kind, className) => make('div', {className: 'card row ends'}, make('div', {style: 'flex:1 1 240px'}, make('h2', {textContent: title}), soft(text)), button('Download', () => word(kind), className));
  head('form', saved());
  show(make('div', {className: 'cols two'}, rail(), make('div', {className: 'pad'}, make('div', {style: 'max-width:760px;padding-top:24px'}, make('h1', {textContent: 'Every section is approved'}), make('p', {className: 'soft', style: 'margin:8px 0 26px', textContent: 'Download the form as a Word file. It still needs review by your IRB.'}),
    copy('Clean copy', 'The consent form without comments.', 'clean', 'main'), copy('Review copy', 'The same form, with the protocol’s words and pages as Word comments.', 'review', ''),
    facts + inside ? make('div', {className: 'note'}, make('b', {textContent: 'Still empty, and marked as blanks in the Word file:'}),
      facts ? make('p', {style: 'margin-top:8px'}, plural(facts, 'site detail') + '. ', button('Open Site details', () => go(doc.id, 'form', 'site'), 'link')) : null,
      inside ? make('p', {style: 'margin-top:8px'}, `${plural(inside, 'blank')} inside the text: `, open.map((s, n) => [n ? ', ' : '', button(s.label, () => { focus = 'blank ' + s.missing.find(m => !m.answer).rule; go(doc.id, 'form', s.id) }, 'link')])) : null) : null))));
}
