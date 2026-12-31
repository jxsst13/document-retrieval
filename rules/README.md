# All rules, by step

This page is made from the rule files and the code. Change the files, then run `uv run python -m docretrieval.drafting.overview`.

| Where | What it holds |
|---|---|
| [`common.toml`](common.toml) | rules for every kind of document: style, accuracy, what to check, how to revise |
| [`consent-form.toml`](consent-form.toml) | rules for every consent form, whichever template it follows |
| [`nih-lead-site.toml`](../templates/nih-lead-site.toml) | NIH lead site model consent (January 2026): headings, fixed wording, questions, and the rules of each section |
| [`checker.py`](../src/docretrieval/drafting/checker.py) | the checks that code does without a model |
| [`settings.toml`](../settings.toml) | which models write and check, and how often a section is revised |

## NIH lead site model consent (January 2026)

### Before drafting: who the consent form is for

The section finder is asked: Which groups of people take part in this study?

- You read passages of a study protocol. Give the full study title exactly as written, without a label such as 'Title:', or an empty text if it is not there. _(consent form)_
- Then describe the patients, or the healthy volunteers if there are no patients: the people who get the treatment, program or tests under study. All arms of a trial belong together. Leave out staff and others who are only interviewed or surveyed. _(consent form)_
- `name`: one to three words, such as Patients. `who`: one plain sentence that says who they are, without the protocol's own labels such as Aim 2. `cites`: the keys of the sentences that show it. _(consent form)_

### 1. Draft

The writer gets these rules, the rules of the section (below), and the evidence.

- You write one section of a consent form for a research study. The reader is a possible participant without medical training who will decide about joining from this text. _(consent form)_
- Use only what the protocol passages say about the reader's own group of participants. Leave out everything about other groups. _(consent form)_
- Speak to the reader as 'you' and call the researchers 'we' or 'the study team'. _(consent form)_
- Never make a risk sound smaller or a benefit surer than the protocol does. _(consent form)_
- A blank does not apply if, for example, it is about samples and none are taken. _(consent form)_
- Aim for school grade 8: short sentences, one idea each, everyday words. Explain a needed technical word in the same sentence. Write out abbreviations or leave them out. _(common)_
- Keep numbers, times, amounts, conditions and how likely something is exact. Accuracy comes before simplicity. _(common)_

How to fill in the answer, which has fixed fields:

- One statement holds one to three sentences on one point. For each, give the keys of the sentences that support all of it, such as P12.3. _(common)_
- If a part has a fixed beginning, write only what comes after it, so that both read as one sentence. _(common)_
- `group` is a short sub-heading for statements that belong together. Leave it empty in parts that do not ask for one. _(common)_
- `missing`: ids from the list of possible blanks whose answer the passages do not give. Do not write statements about those, and do not guess. Leave out ids that do not apply. _(common)_

### 2. Check

Code checks:

- **citation**: Every statement points to at least one sentence of the source.
- **leftover**: No brackets, TBD or other unfilled template text is left.
- **number**: Every number, and every number with a unit of time, stands in the cited sentences.
- **repeat**: No two statements of a section say much the same. Statements about different visits or amounts are no repeat.
- **empty**: Every part that is not optional has text.
- **wording**: The template's fixed wording is unchanged.
- **fragment**: Only the first statement of a part continues the template's fixed beginning. The others are sentences of their own.
- **reading**: The section is no harder to read than the aim (Flesch-Kincaid grade). If it is, the five hardest statements are named.

Two statements count as a repeat when they share 60% of the shorter one's words.

Another model request, separate from the writer, judges:

- You check one section of a draft consent form for a research study against the study protocol. A person will decide about joining from this text. _(consent form)_
- You did not write it. Be exact and look for mistakes. Describe each problem in one specific sentence that says what is wrong and what the protocol says. Leave `problem` empty if there is none. _(common)_

Each statement:

- Is everything in the statement supported by the sentences it cites? Not supported if a number, time, frequency, condition or degree of likelihood differs, if it is more certain than the protocol, or if it adds a fact. _(common)_
- Plain rewording, simpler terms and ordinary explanations of a technical word are fine. _(common)_
- A statement need not say everything: a fact left out is no error in the statement, unless leaving it out makes the statement misleading. _(common)_
- If another sentence supports it but the cited ones do not, it is not supported: name the right sentence. _(common)_
- It must be true for this group of participants. A statement about another group is not supported. _(consent form)_
- It is not supported if it is more reassuring than the protocol. _(consent form)_

The rules of the section:

- Answer each question about the whole section: met, not_met, or not_applicable. Name the statements that cause a not_met. _(common)_
- A point listed as not in the protocol counts as met if it matters here and the passages really do not say it, as not_met if they do say it, and as not_applicable if it does not matter here. _(common)_
- A point does not matter for the study if, for example, it is about samples and none are taken. _(consent form)_

What was left out:

- Go through the passages one by one. Give the facts in them that belong in this section but that no statement gives. Give the sentence that says each one. _(common)_
- Leave out what belongs in other sections of a consent form. Most good sections have none. _(common)_
- Only facts that a person of this group would want to know before deciding. Leave out details for the staff and facts about other groups. _(consent form)_

### 3. Revise

At most 2 times by default (`settings.toml`), and only statements with problems. The writer gets the rules of step 1 again, and:

- A checker has found problems in an earlier version of the section. Under `replace`, give the new statements for every statement listed as having a problem: usually one, more if it should be split, none if it should go. _(common)_
- If you disagree with a problem, return the statement as it was. _(common)_
- Under `add`, give new statements for facts that are missing. _(common)_
- The other statements stay as they are, so do not say the same thing again. _(common)_
- Give the complete `missing` list again. _(common)_

After each revision, step 2 runs again. The version with the fewest serious problems is kept, and of equals the latest. Not counted as serious: reading, repeat, blank.

### 4. Review by a person

Every open note must be edited, deleted or accepted before a section can be approved. The clean copy needs all sections approved. "Check again" runs step 2 on the person's text and never rewrites it.

### Rules of each section

#### WHY IS THIS STUDY BEING DONE?

What belongs in it: Only why the study is done. How it is done belongs in the section 'What will happen during the study': visits, sessions, tests, questionnaires, schedules, how people are put into groups. Even one such detail is too much, such as the number or length of sessions. Naming the treatment or program under study, what kind of thing it is, and what it is compared with is part of the why.

The section finder is asked:

- What is the purpose of this study?
- Who can take part in this study?
- Is the study drug or device approved by the FDA, and for what use?

The writer is told:

- **purpose**: Continue the sentence with what the researchers want to learn. Then say why it matters: the health problem, what is not known yet, and what the answer will be used for. Name what is being studied, but do not describe what participants will do. Two to four statements. Fixed beginning: "The purpose of this research study is ..."
- **why_you**: Complete the sentence with why the reader could be a participant. Give the main reason only, not the full list of entry criteria. One or two statements. Fixed beginning: "We are asking you to join this research study because you ..."
- **investigational** (optional): Only if an investigational drug or device is used. Say: [name] is considered investigational, which means that it has not been approved by the U.S. Food and Drug Administration (FDA) to treat [condition]. If it is approved for another use, say for which, and why it is tested here. Leave empty if the study has no drug or device.

The writer and the checker both get:

- **what_and_why**: Does the section say what is being studied, what the researchers want to learn, and why?
- **why_not_how**: Does the section stay with why the study is done, and is every statement free of details on how it is done or what participants will do (visits, number or length of sessions, tests, questionnaires, schedules, how people are put into groups)? Naming what is studied and what it is compared with is fine.
- **why_reader**: Does the section say why the reader is being asked to join, correctly for this group of participants?
- **no_promise**: Does the section avoid saying or hinting that the treatment under study is already known to work?
- **fda_status**: If the study uses an investigational drug or device, does the section say that it is investigational? Not applicable without a drug or device. If the protocol does not say, a blank: FDA approval status of the study drug or device.

Always noted for the person when the part has text:

- **investigational**: Please confirm the FDA status. It may have changed since the protocol was written.

#### WHAT WILL HAPPEN DURING THE STUDY?

The section finder is asked:

- What will participants go through in this study (visits, tests, questionnaires, randomization)?
- Which samples are collected, and is genetic testing done on them?
- Which parts of the study are audio or video recorded?

The writer is told:

- **overview**: Continue the sentence with a short overview of what the participant does. One or two statements. Fixed beginning: "If you decide to take part in this study, you will be asked to ..."
- **steps**: Everything the study does with or asks of the participant, step by step in the order it happens. Give each statement a `group`: a short sub-heading such as 'Before you start', 'If you are in the ... group' or 'Follow-up'. Say what is done, how often, how long it takes and where, as far as the passages say. Say which parts are optional. Do not describe care the participant would get anyway in detail.

The writer and the checker both get:

- **all_procedures**: Does the section name every study procedure, visit, test and set of questionnaires that this group of participants goes through?
- **randomization**: If participants are randomized, does the section explain in plain words that chance decides the group, what the chances are, and what each group gets?
- **optional_parts**: If the protocol says that a procedure is optional or can be refused, does the section say so?
- **place**: Does the section say where the procedures take place? If the protocol does not say, a blank: where the study procedures take place.
- **recording**: If sessions are audio or video recorded, does the section say so?
- **messages**: If the study team sends e-mails, texts or other messages to participants, does the section say so?
- **samples**: If samples such as blood or tissue are collected, does the section say which, and whether whole genome sequencing will or might be done? Not applicable without samples. If the protocol does not say, a blank: whether samples will be used for whole genome sequencing.
- **hospital_stay**: If the study requires a stay in a hospital, does the section say so? Not applicable without one.

#### WHAT ARE THE RISKS AND DISCOMFORTS OF BEING IN THE STUDY?

The section finder is asked:

- What risks, side effects or discomforts could participants face?
- What are the risks in pregnancy, and is birth control required?
- Which study procedures use radiation?

The writer is told:

- **risks**: The risks and discomforts, both physical and other (emotional, legal, money, privacy). Give each statement a `group`: the test or treatment the risk comes from, such as 'Questionnaires'. For physical risks say how likely and how serious they are, as far as the passages say. Say what the study team does if the risk happens, if the passages say so. If death is a foreseeable result, include: Some risks described in this consent document, if severe, may cause death.
- **pregnancy** (optional): Only if the passages say that something done in the study may harm, or has unknown effects on, a pregnancy or an unborn baby. Leaving pregnant people out of the study is not a reason by itself.
- **radiation** (optional): Only if the study itself uses radiation, such as X-rays or CT scans done for research.

The writer and the checker both get:

- **by_procedure**: Is each risk listed under the test or treatment that it comes from?
- **how_likely**: For every physical risk, does the section say how likely and how serious it is? If the protocol does not say, a blank: how likely and how serious each physical risk is.
- **other_harms**: Does the section cover harms that are not physical, such as emotional upset, when the protocol describes them?
- **privacy**: Does the section mention the risk that private information could be seen by others? If the protocol does not say, a blank: the risk of a loss of privacy, in the site's own wording.
- **not_played_down**: Does the section describe the risks without playing them down or leaving out a condition or a serious outcome that the protocol gives?
- **death**: If death is a foreseeable result of something done in the study, does the section say so? Not applicable otherwise.

Always noted for the person when the part has text:

- **pregnancy**: This text was written from the protocol. NIH has approved wording for pregnancy risks in its Consent Library, which this app does not have. Compare the two, or use your own IRB's wording.
- **radiation**: This text was written from the protocol. NIH requires its own approved radiation wording, from its Consent Library, which this app does not have. Replace the text with it, or with your own IRB's wording if the study does not follow NIH's rules.
