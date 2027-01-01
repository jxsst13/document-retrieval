// The consent form part of the page. web/routes.py puts it into web/page.html, whose helpers and variables it uses.

async function consent() {
  if (!doc) return $('results').replaceChildren(make('p', {className: 'soft', textContent: 'Choose a study protocol first.'}));
  const at = doc;
  try { const saved = await call(`/api/documents/${doc.id}/consent`); if (at != doc || mode != 'consent') return; form = saved.id ? saved : null } catch (e) { return say(e.message, true) }
  if (form) return review();
  $('results').replaceChildren(make('p', {className: 'soft', textContent: 'Press Draft the consent form. It takes several minutes.'}));
}

function draft() {
  work(() => call(`/api/documents/${doc.id}/consent/draft`, {template: $('template').value, ...wish()}), result => { form = result; place = 0; review() });
}

function named(text, s) {                        // the keys that code and models use (S25, P12.3) as words a person can follow
  return text.split(/\b([SP]\d+(?:\.\d+)?)\b/).map((part, n) => {
    const other = n % 2 && s.statements.find(t => t.id == part), passage = n % 2 && s.passages[part.split('.')[0]];
    if (other) return make('button', {className: 'jump', title: 'Go to this statement', textContent: `“${other.text.split(/\s+/).slice(0, 8).join(' ')} …”` + (other.group ? ` under “${other.group}”` : ''), onclick: () => go($('text-' + other.id).closest('.st'))});
    return passage?.page ? `page ${passage.page}` : part;
  });
}

function go(to) {
  to.scrollIntoView({block: 'center'});
  to.classList.add('found'); setTimeout(() => to.classList.remove('found'), 2500);
}

const notes = x => x.problems.filter(p => !p.accepted && p.must_fix !== false).length + x.undecided.length, is_ready = x => x.approved && !notes(x);
const empty_fields = () => Object.keys(site_fields()).filter(f => !form.fields[f]).length;
const site_fields = () => options.templates.find(t => t.id == form.template).fields;

function tabs() {                                // place -1: the site details, which stand in many sections
  const tab = (n, text, title) => make('button', {className: n == place ? 'on' : '', textContent: text, title, onclick: async () => { if (await save_edits()) { place = n; review(); $('tabs').scrollIntoView({block: 'nearest'}) } }});
  $('tabs').replaceChildren(...(Object.keys(site_fields()).length ? [tab(-1, 'Site details' + (empty_fields() ? ` (${empty_fields()} empty)` : ' ✓'), 'Names, telephone numbers and other facts of your site')] : []),
    ...form.sections.map((x, n) => tab(n, x.label + (notes(x) ? ` (${notes(x)})` : is_ready(x) ? ' ✓' : ''), notes(x) ? `Open notes and choices: ${notes(x)}` : is_ready(x) ? 'Approved' : 'Not approved yet')));
}

const word_buttons = () => [make('h3', {textContent: 'Word file'}),
  make('div', {className: 'bar'}, make('button', {textContent: 'Review copy, with evidence', onclick: () => word('review')}),
    make('button', {textContent: 'Clean copy', disabled: form.sections.some(x => !is_ready(x)), title: 'Ready when every section is approved', onclick: () => word('clean')}))];

function details() {
  $('results').replaceChildren(make('h2', {id: 'question', textContent: 'Site details'}),
    make('p', {className: 'soft', textContent: 'Type each fact once. The app puts it in every section that needs it. What you leave empty stays a marked blank in the Word file.'}),
    ...Object.entries(site_fields()).map(([f, label]) => make('label', {className: 'field'}, label[0].toUpperCase() + label.slice(1), make('textarea', {id: 'field-' + f, value: form.fields[f] || '', rows: 1, style: 'min-height:0;field-sizing:content'}))),
    make('div', {className: 'bar'}, make('button', {className: 'busy', textContent: 'Save', onclick: () => save_edits()})), ...word_buttons());
  buttons();
}

function review() {
  place = Math.min(place, form.sections.length - 1);
  tabs();
  if (place < 0) return details();
  const s = form.sections[place], left = notes(s), blanks = options.templates.find(t => t.id == form.template).sections.find(x => x.id == s.id).blanks;
  let seen = 0;
  const problems = list => list.map(p => make('div', {className: 'problem ' + (p.accepted || p.must_fix === false ? 'ok' : 'open')}, make('span', {}, p.accepted ? 'Accepted: ' : p.must_fix === false ? 'Nice to have: ' : 'Must fix: ', ...named(p.statement ? p.text.replace(/^This (statement )?(?=says|does)/, 'The statement above ') : p.text, s),
      ...(p.points || []).map(t => make('div', {}, '• ', ...named(t, s))), p.detail ? make('div', {className: 'soft'}, ...named(p.detail, s)) : '', p.pages ? make('div', {className: 'soft'}, `See ${p.pages}.`) : ''),
    p.accepted || p.must_fix === false ? null : make('button', {textContent: 'OK as it is', onclick: () => save_edits({accepted: [[p.statement, p.text]]})})));
  const cites = keys => [...new Set(keys.map(c => c.split('.')[0]))].filter(k => s.passages[k]).map(k => make('button', {className: 'cite', style: 'background:var(--mint)', title: s.passages[k].heading, textContent: s.passages[k].page ? `p. ${s.passages[k].page}` : k,
    onclick: e => { const q = e.target.closest('.st').querySelector('.quote'); q.hidden = false; q.textContent = `${s.passages[k].heading}: ${s.passages[k].text}`; if (doc.kind == 'pdf') show(k) }}));
  const written = i => {
    const rows = [], own = s.statements.filter(t => t.block == i.block);
    let group = '';
    if (i.review && own.length) rows.push(make('div', {className: 'problem', textContent: `Reminder: ${i.review}`}));
    for (const t of own) {
      if (t.group != group) { group = t.group; if (group) rows.push(make('h3', {textContent: group})) }
      rows.push(make('div', {className: 'st'}, make('textarea', {value: t.text, id: 'text-' + t.id, rows: Math.ceil(t.text.length / 75), ariaLabel: 'Statement'}),
        make('div', {className: 'bar'}, ...cites(t.cites), t.edited ? make('span', {className: 'soft', textContent: 'changed by you'}) : null),
        make('p', {className: 'quote', hidden: true}), ...problems(s.problems.filter(p => p.near == t.id))));
    }
    return rows;
  };
  const choice = i => [make('div', {className: 'st choice'}, make('label', {className: 'field'}, i.ask,
      make('select', {id: 'choice-' + i.block, onchange: e => e.target.value && save_edits({choices: {[i.block]: e.target.value}})},
        ...(i.option ? [] : [make('option', {value: '', textContent: 'Please choose'})]), ...i.options.map(o => make('option', {value: o.id, textContent: o.label, selected: o.id == i.option})))),
    i.option ? make('div', {className: i.by == 'person' ? 'bar' : 'problem open'}, make('span', {}, i.by == 'person' ? (i.cites.length ? 'Confirmed by you' : 'Chosen by you') : 'The app chose this. Is it right? See', ...cites(i.cites)),
        i.by == 'person' ? null : make('button', {textContent: 'Yes, keep it', onclick: () => save_edits({choices: {[i.block]: i.option}})}))
      : make('div', {className: 'problem open'}, make('span', {textContent: 'The app could not settle this from the protocol. Please choose.'})),
    make('p', {className: 'quote', hidden: true}))];
  const ready_made = i => [make('div', {className: 'fixed'}, ...i.paragraphs.map(parts => make('p', {}, i.style == 'bullets' ? '• ' : '', ...parts.map(p => p.field
    ? make('button', {className: p.value ? 'jump' : 'jump blank', textContent: p.value || `[${p.label}]`, title: 'Change it under Site details', onclick: async () => { if (await save_edits()) { place = -1; review(); $('field-' + p.field).focus() } }}) : p.text))))];
  const rows = s.items.flatMap(i => {
    const inside = {written, choice, text: ready_made}[i.type](i);
    return i.heading && inside.length ? [make('h3', {textContent: i.heading}), ...inside] : inside;
  });
  $('results').replaceChildren(
    make('h2', {id: 'question', textContent: s.heading}),
    make('p', {className: 'soft', textContent: `${form.title || 'No study title found'}. For ${form.group}`}),
    make('p', {className: 'soft'}, s.unchecked ? 'Changed since the last check. ' : '', left ? `${left} ${left == 1 ? 'point needs' : 'points need'} your decision, in yellow. ` : 'Nothing is open here. ',
      left ? make('button', {className: 'jump', textContent: 'Show the next one', onclick: () => { const all = [...document.querySelectorAll('.problem.open')]; go(all[seen++ % all.length]) }}) : null),
    make('p', {className: 'soft', textContent: (s.items.some(i => i.type == 'text') ? 'Text with a grey bar is the template\'s own and cannot be changed here. ' : '') + (s.statements.length ? 'Text on blue was written by the app. You can change it. To delete a statement, clear its box.' : '')}),
    ...s.warnings.map(w => make('p', {className: 'error', textContent: w})),
    ...problems(s.problems.filter(p => !p.near)), ...rows,
    ...(s.missing.length ? [make('h3', {textContent: 'Not in the protocol, for the site to fill in'})] : []),
    ...s.missing.map(m => make('label', {className: 'field'}, blanks[m.rule], make('textarea', {className: 'gap', id: 'blank-' + m.rule, value: m.answer, placeholder: 'Stays a marked blank if empty'}))),
    make('div', {className: 'bar'},
      s.statements.length ? make('button', {className: 'busy', textContent: 'Check again', onclick: check_again}) : null,
      make('button', {className: left ? 'busy wait' : 'busy', textContent: is_ready(s) ? 'Approved ✓ (undo)' : 'Approve this section', title: left ? 'First settle every point in yellow' : '', onclick: () => save_edits({approved: !is_ready(s)})}),
      left ? make('span', {className: 'soft', textContent: `${left} open ${left == 1 ? 'point' : 'points'} to deal with first`}) : null),
    ...word_buttons());
  buttons();
}

function changes() {
  const s = form.sections[place], texts = {}, blanks = {};
  for (const t of s.statements) { const v = $('text-' + t.id)?.value; if (v != null && v.trim() != t.text) texts[t.id] = v }
  for (const m of s.missing) { const v = $('blank-' + m.rule)?.value; if (v != null && v.trim() != m.answer) blanks[m.rule] = v }
  return {texts, answers: blanks, any: Object.keys(texts).length + Object.keys(blanks).length > 0};
}

async function save_fields() {
  const fields = Object.fromEntries(Object.keys(site_fields()).map(f => [f, $('field-' + f)?.value.trim()]).filter(([f, v]) => v != null && v != (form.fields[f] || '')));
  if (!Object.keys(fields).length) return true;
  try { form = await call(`/api/documents/${doc.id}/consent/fields`, {draft: form.id, fields}, 'PUT'); review(); return true } catch (e) { say(e.message, true); return false }
}

async function save_edits(more = {}) {           // sends only what changed; an edit takes the approval back
  if (place < 0) return save_fields();
  const {any, ...edits} = changes(), s = form.sections[place];
  if (!any && !Object.keys(more).length) return true;
  try {
    form.sections[place] = await call(`/api/documents/${doc.id}/consent/${s.id}`, {draft: form.id, approved: any || more.choices ? false : s.approved, ...edits, ...more}, 'PUT');
    review(); return true;
  } catch (e) { say(e.message, true); return false }
}

async function check_again() {
  if (!await save_edits()) return;
  const n = place;
  work(() => call(`/api/documents/${doc.id}/consent/${form.sections[n].id}/check`, {draft: form.id, ...wish()}), s => { form.sections[n] = s; review() });
}

async function word(copy) {
  if (!await save_edits()) return;
  if (copy == 'clean' && form.sections.some(x => !is_ready(x))) return say('Approve every section first.', true);
  make('a', {href: `/api/documents/${doc.id}/consent/word?copy=${copy}`, download: ''}).click();
}
