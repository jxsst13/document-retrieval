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

### Before a section is written: which ready-made text fits

- A consent form has ready-made texts for some points. For each choice, pick the option that the passages of the protocol show to be right, and give the keys of the sentences that show it. _(common)_
- First ask whether the passages mention what the choice is about at all. If they do not, the answer is `unclear`, neither yes nor no. _(common)_
- Pick `unclear` if the passages do not say it. Do not go by what is usual: a person will then decide. _(common)_

### 1. Draft

The writer gets these rules, the rules of the section (below), and the evidence.

- You write one section of a consent form for a research study. The reader is a possible participant without medical training who will decide about joining from this text. _(consent form)_
- Use only what the protocol passages say about the reader's own group of participants. Leave out everything about other groups. _(consent form)_
- Speak to the reader as 'you' and call the researchers 'we' or 'the study team'. _(consent form)_
- Be tactful about death. State it plainly where it is a risk. Do not name the reader's own death as an event of the study, such as a reason why treatment ends or something that is recorded. _(consent form)_
- Never make a risk sound smaller or a benefit surer than the protocol does. _(consent form)_
- A blank does not apply if, for example, it is about samples and none are taken. _(consent form)_
- Aim for school grade 8: short sentences, one idea each, everyday words. Explain a needed technical word in the same sentence. Write out abbreviations or leave them out. _(common)_
- Write for the reader, not about the protocol. Never mention the protocol, or what it does or does not say. A fact it does not give is left out of the text. _(common)_
- Say each thing once, in one place. Put facts that belong together into one statement instead of one statement for each. _(common)_
- Keep numbers, times, amounts, conditions and how likely something is exact. Accuracy comes before simplicity. _(common)_

Only when the section also has passages of other documents, such as package inserts:

- A package insert lists far more than a consent form should. Of each drug or device, give the serious risks it warns about, above all those in a boxed warning, and the common side effects. Leave out rare ones that are not serious, laboratory values, advice for doctors, and risks of uses that this study does not have. _(consent form)_
- Its numbers are about the people in earlier studies, not about the reader. Say so, such as 'In earlier studies, about 2 in 10 people had ...'. If it has numbers for several groups, take the group closest to this study by illness, dose and treatment. If none is close, say how likely the risk is in words. _(consent form)_
- Passages of other documents follow those of the protocol, each under the name of its document. What is said above about the protocol passages holds for them too, and you cite them in the same way. _(common)_
- The protocol decides what applies to the reader. Use another document only for something that the protocol shows the reader gets or does, and only for what this section asks for. If the two differ, follow the protocol. _(common)_
- Write facts on the same thing from both into one statement and cite both. Do not name the other documents in the text. _(common)_

How to fill in the answer, which has fixed fields:

- One statement holds one to three sentences on one point. For each, give the keys of the sentences that support all of it, such as P12.3. _(common)_
- If a part has a fixed beginning, write only what comes after it, so that both read as one sentence. _(common)_
- `group` is a short sub-heading for statements that belong together. Leave it empty in parts that do not ask for one. _(common)_
- `missing`: ids from the list of possible blanks whose answer the passages do not give. Do not write statements about those, and do not guess. Leave out ids that do not apply. _(common)_

### 2. Check

Code checks:

- **citation**: Every statement points to at least one sentence of the source.
- **leftover**: No brackets, TBD or other unfilled template text is left.
- **number**: Every number, and every number with a unit of time, stands in the cited sentences or in the headings above them ("Day 1 – Day 14").
- **empty**: Every part that is not optional has text.
- **wording**: The template's fixed wording is unchanged.
- **source**: No statement speaks about the source instead of to the reader ("The protocol does not say ...").
- **fragment**: Only the first statement of a part continues the template's fixed beginning. The others are sentences of their own.
- **reading**: The section is no harder to read than the aim (Flesch-Kincaid grade). If it is, the five hardest statements are named.

Another model request, separate from the writer, judges:

- You check one section of a draft consent form for a research study against the study protocol. A person will decide about joining from this text. _(consent form)_
- You did not write it. Be exact and look for mistakes. _(common)_
- `problem` is a note to the person who reviews the draft. Start with what to do (Add ..., Change ... to ..., Confirm ...), make one point, and use at most 25 words. Do not give keys here. Leave it empty if there is no problem. _(common)_
- `detail` tells the same person why, in one plain sentence of at most 25 words. Do not repeat the note, do not quote the draft and do not give keys. Leave it empty if the note says enough. _(common)_
- `where` lists the keys of the statements and protocol sentences that the note rests on, and nothing else. _(common)_
- `must_fix` is true for a wrong fact, and for a gap that could change what the reader decides, expects or does, or that could put them at risk. It is false for small details, for style, and for a fact that would fit better elsewhere. If unsure, true. _(common)_

Each statement:

- Is everything in the statement supported by the sentences it cites? Not supported if a number, time, frequency, condition or degree of likelihood differs, if it is more certain than the protocol, or if it adds a fact. _(common)_
- Plain rewording, simpler terms and ordinary explanations of a technical word are fine. _(common)_
- A statement need not say everything: a fact left out is no error in the statement, unless leaving it out makes the statement misleading. _(common)_
- If the cited sentences do not support it, or only in part, but other sentences in the passages do, it is supported and no problem. List the keys of those sentences in `also`. Otherwise leave `also` empty. _(common)_
- It must be true for this group of participants. A statement about another group is not supported. _(consent form)_
- It is not supported if it is more reassuring than the protocol. _(consent form)_

The rules of the section:

- Answer each question about the whole section: met, not_met, or not_applicable. Name the statements that cause a not_met. _(common)_
- A point listed as not in the protocol counts as met if it matters here and the passages really do not say it, as not_met if they do say it, and as not_applicable if it does not matter here. _(common)_
- If a question that is not met concerns several things, list them in `points`: at most five short lines, similar things together, the most important first. Otherwise leave `points` empty. _(common)_
- A point does not matter for the study if, for example, it is about samples and none are taken. _(consent form)_

What was left out:

- Go through the passages one by one. Give the facts in them that belong in this section but that no statement gives. Give the sentence that says each one. _(common)_
- Leave out what belongs in other sections of a consent form, and further detail on a point that the section already makes clearly. Most good sections have none. _(common)_
- Only facts that a person of this group would want to know before deciding. Leave out details for the staff and facts about other groups. _(consent form)_

What is said twice:

- Name a statement only if it tells the reader nothing that one other statement of the section does not say already. Name that other statement too. _(common)_
- Statements that share words or numbers but are about different things, visits or times are no repeat. Neither is a short overview followed by the details. _(common)_

Only when the section also has passages of other documents:

- Some passages come from other documents than the protocol, each under the name of its document. They count as evidence in all questions above, in the same way as the protocol. _(common)_
- A statement is not supported if it uses another document for something that the protocol does not show the reader gets or does, or if it contradicts the protocol. _(common)_
- From a package insert, only a serious risk or a common side effect of something that participants get in the study can be an omission. Rare effects that are not serious, laboratory values, advice for doctors and other uses are none. _(consent form)_
- A drug or device counts as covered if the section gives the serious risks and the common side effects that its own package insert names. _(consent form)_

### 3. Revise

At most 2 times by default (`settings.toml`), and only statements with problems. The writer gets the rules of step 1 again, and:

- A checker has found problems in an earlier version of the section. Under `replace`, give the new statements for every statement listed as having a problem: usually one, more if it should be split, none if it should go. _(common)_
- If you disagree with a problem, return the statement as it was. _(common)_
- Under `add`, give new statements for facts that are missing. _(common)_
- The other statements stay as they are, so do not say the same thing again. _(common)_
- Give the complete `missing` list again. _(common)_

After each revision, step 2 runs again. The version with the fewest problems that must be fixed is kept, and of equals the latest. Never must be fixed: reading, repeat, blank.

### 4. Review by a person

Every note that must be fixed has to be dealt with, by an edit or by accepting the text, before a section can be approved. The clean copy needs all sections approved. "Check again" runs step 2 on the person's text and never rewrites it.

### Rules of each section

#### WHO DO YOU CONTACT ABOUT THIS STUDY?

The template's own text, put in by code:

- **contact**: 10 words

#### KEY INFORMATION ABOUT THIS RESEARCH

What belongs in it: Only the few facts that matter most for the decision. The other sections of the form give the details.

The section finder is asked:

- Can children, or adults who cannot decide for themselves, take part, and who gives permission for them?

Written last, from the passages that these sections cite: Purpose, Procedures, Duration, Risks, Benefits, Other options.

The template's own text, put in by code:

- **opening**: 97 words
- **closing**: 88 words

Choices:

- **who_consents**: Can children, or adults who cannot decide for themselves, take part in this study? No, only adults who decide for themselves / Yes, children: a parent gives permission / Yes, adults who cannot decide: a representative gives permission

The writer is told:

- **summary**: A short overview that helps the reader decide, not a shorter copy of the whole form. Give what matters most to this group: what is studied and why, what they would do, how long it takes, the main risks, possible benefits, and other choices. 6 to 12 statements, the most important first. Leave `group` empty.

The writer and the checker both get:

- **short**: Is the overview short, with only what helps the reader decide, and not every detail of the study?
- **decision**: Does the overview say what is studied, what the reader would do, how long it takes, and the main risks, as far as the passages say?
- **no_promise**: Does the overview avoid saying or hinting that the treatment under study is already known to work?

#### IT IS YOUR CHOICE TO TAKE PART IN THE STUDY

The template's own text, put in by code:

- **choice**: 72 words

#### WHY IS THIS STUDY BEING DONE?

What belongs in it: Only why the study is done. How it is done belongs in the section 'What will happen during the study': visits, sessions, tests, questionnaires, schedules, how people are put into groups. Even one such detail is too much, such as the number or length of sessions. Naming the treatment or program under study, what kind of thing it is, and what it is compared with is part of the why.

The section finder is asked:

- What is the purpose of this study?
- Who can take part in this study?
- Is the study drug or device approved by the FDA, and for what use?

The writer is told:

- **purpose**: Continue the sentence with what the researchers want to learn. Then say why it matters: the health problem, what is not known yet, and what the answer will be used for. Name what is being studied, but do not describe what participants will do. Two to four statements. Fixed beginning: "The purpose of this research study is ..."
- **why_you**: Complete the sentence with why the reader could be a participant. Give the main reason only, not the full list of entry criteria. One or two statements. Fixed beginning: "We are asking you to join this research study because you ..."
- **investigational** (optional): Only if the study tests a drug or device. Say in plain words for each one whether the U.S. Food and Drug Administration (FDA) has approved it, and for what. If it is not approved for the use in this study, say: [name] is considered investigational, which means that it has not been approved by the FDA to treat [condition], and why it is tested here. An investigational new drug application (IND) or investigational device exemption (IDE) is permission to test, not approval: say that the FDA allows it to be tested in research, without these terms. Leave empty if the study tests no drug or device.

The writer and the checker both get:

- **what_and_why**: Does the section say what is being studied, what the researchers want to learn, and why?
- **why_not_how**: Does the section stay with why the study is done, and is every statement free of details on how it is done or what participants will do (visits, number or length of sessions, tests, questionnaires, schedules, how people are put into groups)? Naming what is studied and what it is compared with is fine.
- **why_reader**: Does the section say why the reader is being asked to join, correctly for this group of participants?
- **no_promise**: Does the section avoid saying or hinting that the treatment under study is already known to work?
- **fda_status**: If the study tests a drug or device, does the section say in plain words, for each one, whether the FDA has approved it and for what, or that it is investigational? Permission to test (IND, IDE) must not be called approval. Not applicable if the study tests no drug or device. If the protocol does not say, a blank: FDA approval status of the study drug or device.

Always noted for the person when the part has text:

- **investigational**: Please confirm the FDA status. It may have changed since the protocol was written.

#### WHAT WILL HAPPEN DURING THE STUDY?

The section finder is asked:

- What will participants go through in this study (visits, tests, questionnaires, randomization)?
- Which samples are collected, and is genetic testing done on them?
- Which parts of the study are audio or video recorded?

The writer is told:

- **overview**: Continue the sentence with a short overview of what the participant does. One or two statements. Fixed beginning: "If you decide to take part in this study, you will be asked to ..."
- **steps**: Everything the study does with or asks of the participant, step by step in the order it happens. Give each statement a `group`: a short sub-heading such as 'Before you start', 'If you are in the ... group' or 'Follow-up'. Say what is done, how often, how long it takes and where, as far as the passages say. Say which parts are optional. Put what is done at the same visit together. Leave out what only the staff needs to know, and do not describe care the participant would get anyway in detail.

The writer and the checker both get:

- **all_procedures**: Does the section name every study procedure, visit, test and set of questionnaires that this group of participants goes through?
- **randomization**: If participants are randomized, does the section explain in plain words that chance decides the group, what the chances are, and what each group gets?
- **optional_parts**: If the protocol says that a procedure is optional or can be refused, does the section say so?
- **place**: Does the section say where the procedures take place? If the protocol does not say, a blank: where the study procedures take place.
- **recording**: If sessions are audio or video recorded, does the section say so?
- **messages**: If the study team sends e-mails, texts or other messages to participants, does the section say so?
- **samples**: If samples such as blood or tissue are collected, does the section say which, and whether whole genome sequencing will or might be done? Not applicable without samples. If the protocol does not say, a blank: whether samples will be used for whole genome sequencing.
- **hospital_stay**: If the study requires a stay in a hospital, does the section say so? Not applicable without one.

#### HOW LONG WILL THE STUDY TAKE?

What belongs in it: Only how long taking part lasts, the number and length of visits, and the time between them. What happens at the visits belongs in the section 'What will happen during the study'.

The section finder is asked:

- What will participants go through in this study (visits, tests, questionnaires, randomization)?

The writer is told:

- **duration**: Complete the sentence with how long one participant is in the study. Then say how many visits or contacts there are, about how long each takes, how far apart they are, and any longer follow-up, even if it only uses medical records. Two to four statements. Fixed beginning: "If you agree to take part in this study, your involvement is expected to last for ..."

The writer and the checker both get:

- **total_time**: Does the section say how long one participant is in the study, including follow-up? If the protocol does not say, a blank: how long one participant is in the study.
- **visits**: Does the section say how many visits or contacts there are, and about how long each takes? If the protocol does not say, a blank: how many visits there are and how long each takes.

#### HOW MANY PEOPLE WILL PARTICIPATE IN THIS STUDY?

The section finder is asked:

- How many people will take part in this study, in total and at each site?

The template's own text, put in by code:

- **site**: 13 words

The writer is told:

- **total**: One statement with the number of people of the reader's own group who are planned in the whole study, at all sites together, and at how many sites. Do not count people of other groups.

The writer and the checker both get:

- **total**: Does the section give the planned number of people of the reader's own group in the whole study? If the protocol does not say, a blank: number of people planned in the whole study.

#### WHAT ARE THE RISKS AND DISCOMFORTS OF BEING IN THE STUDY?

The section finder is asked:

- What risks, side effects or discomforts could participants face?
- What are the risks in pregnancy, and is birth control required?
- Which study procedures use radiation?
- For which drugs, devices or procedures does the protocol refer to another document, such as a package insert or an investigator's brochure?

Other documents, such as package inserts, are asked:

- What serious risks does the document warn about, such as in a boxed warning or under warnings and precautions?
- What are the most common side effects or adverse reactions, and how often do they occur?
- What are the risks in pregnancy and breastfeeding, and is birth control advised?

The writer is told:

- **risks**: The risks and discomforts, both physical and other (emotional, legal, money, privacy). Give each statement a `group`: the test or treatment the risk comes from, such as 'Questionnaires'. For each drug, device or procedure, give the serious risks first, then the common ones. Put risks that are about equally likely and serious into one statement. For physical risks say how likely and how serious they are, as far as the passages say. If several studies give numbers for the same risk, use those closest to this study. Say what the study team does if the risk happens, if the passages say so. If death is a foreseeable result, include: Some risks described in this consent document, if severe, may cause death.
- **pregnancy** (optional): Only if the passages say that something done in the study may harm, or has unknown effects on, a pregnancy or an unborn baby. Leaving pregnant people out of the study is not a reason by itself.
- **radiation** (optional): Only if the study itself uses radiation, such as X-rays or CT scans done for research.

The writer and the checker both get:

- **by_procedure**: Is each risk listed under the test or treatment that it comes from?
- **how_likely**: For every physical risk, does the section say how likely and how serious it is, as far as the protocol says? If the protocol does not say, a blank: how likely and how serious the physical risks are, where the text does not say.
- **each_treatment**: Does the section give the risks of every drug, device and invasive procedure that the passages show participants get in the study? One whose risks the section gives only in part, while the passages refer to another document, such as a package insert, for the rest, does not count as covered. If not, list the ones that are not covered in `points`, in this order: first what is done only for the study, starting with the line with 'For the study:', then what the protocol shows to be part of the usual care, starting with 'Usual care, confirm if needed:', then the rest. Put similar things on one line. Name a document only where the protocol names one. Start the note with: The form does not give the risks of these. Add them, or confirm that they are not needed. _(only the checker: a note for the person)_
- **birth_control**: If the protocol warns about pregnancy or breastfeeding, or requires birth control, does the section say so, for women and for men as far as it applies to each, and for how long? Not applicable otherwise.
- **other_harms**: Does the section cover harms that are not physical, such as emotional upset, when the protocol describes them?
- **privacy**: Does the section mention the risk that private information could be seen by others? If the protocol does not say, a blank: the risk of a loss of privacy, in the site's own wording.
- **not_played_down**: Does the section describe the risks without playing them down or leaving out a condition or a serious outcome that the protocol gives?
- **death**: If death is a foreseeable result of something done in the study, does the section say so? Not applicable otherwise.

Always noted for the person when the part has text:

- **risks**: A protocol often leaves out the known risks of an approved drug or a standard procedure, such as a blood draw. Compare this part with the package insert or investigator's brochure and with your site's own approved wording.
- **pregnancy**: This text was written from the protocol. NIH has approved wording for pregnancy risks in its Consent Library, which this app does not have. Compare the two, or use your own IRB's wording.
- **radiation**: This text was written from the protocol. NIH requires its own approved radiation wording, from its Consent Library, which this app does not have. Replace the text with it, or with your own IRB's wording if the study does not follow NIH's rules.

#### WHAT ARE THE BENEFITS OF BEING IN THE STUDY?

The section finder is asked:

- What benefits could participants or others get from this study?

Choices:

- **benefit**: Could a participant benefit from the study itself? No / Possibly, but not surely

The writer is told:

- **possible**: Complete the sentence with the possible benefit and, if the passages say it, how likely it is. Do not claim that the treatment under study works. Payment and free tests are not benefits. One or two statements. Fixed beginning: "However, the potential benefit to you might be ..." _(only if benefit is might_not)_
- **others**: Complete the sentence with what the study may teach and whom that could help. One statement. Fixed beginning: "In the future, other people might benefit from this study because ..."

The writer and the checker both get:

- **no_promise**: Does the section avoid saying or hinting that the treatment under study is already known to work?
- **no_payment**: Is the section free of payment, reimbursement and free tests as benefits?

#### WHAT OTHER OPTIONS ARE THERE FOR YOU?

The section finder is asked:

- What other treatments or care could people choose instead of taking part in this study?

The template's own text, put in by code:

- **discuss**: 21 words

The writer is told:

- **options**: Complete the sentence with the other treatments or care the reader could choose. If the reader could get the treatment under study without joining, say so. One to three statements. Fixed beginning: "Instead of being in this study, you could ..."

The writer and the checker both get:

- **alternatives**: Does the section name the other treatments or care that the protocol gives? If the protocol does not say, a blank: other treatments or care that people could choose instead.
- **same_treatment**: If the protocol says that the treatment under study can also be had outside the study, does the section say so? Not applicable otherwise.

#### DISCUSSION OF FINDINGS

The section finder is asked:

- Will participants get their own test results, findings that matter for their health, or the outcome of the study?

The template's own text, put in by code:

- **new**: 55 words

The writer is told:

- **results**: Say whether and how participants get their own results, results found by chance that matter for their health, and the outcome of the whole study. If the protocol says that no results are given, say that. One to three statements.

The writer and the checker both get:

- **results**: Does the section say whether participants get results? If the protocol does not say, a blank: whether and how participants get their results.

#### EARLY WITHDRAWAL FROM THE STUDY

What belongs in it: Only stopping early by decision of the study team, and what follows. That the reader may leave at any time stands in another section.

The section finder is asked:

- When can participants be taken off the treatment or out of the study, and how are they followed afterwards?

The writer is told:

- **reasons**: The reasons for which the study team may stop the study treatment or end the reader's participation, even if the reader wants to go on. Then say whether the reader is still followed for safety, and for how long. Use `group` for sub-headings such as 'Reasons we may stop your participation' and 'What happens then'.

The writer and the checker both get:

- **reasons**: Does the section give the reasons for which the study team may stop a person's participation? If the protocol does not say, a blank: reasons for which the study team may end a person's participation.
- **after**: Does the section say whether, and for how long, people are followed after they stop? If the protocol does not say, a blank: whether and how long people are followed after they stop early.

#### STORAGE, SHARING AND FUTURE RESEARCH USING YOUR SPECIMENS AND DATA

The section finder is asked:

- How are samples and data stored, shared with others, or kept for future research?
- Which samples are collected, and is genetic testing done on them?

The template's own text, put in by code:

- **permit_saved**: 30 words _(only if boxes is yes)_ _(only if saved is yes)_
- **shared**: 154 words
- **permit_deidentified**: 27 words _(only if boxes is yes)_ _(only if deidentified is yes)_
- **permit_identifiable**: 27 words _(only if boxes is yes)_ _(only if identifiable is yes)_
- **sharing_risks**: 99 words
- **change_mind**: 92 words
- **how_long**: 11 words

Choices:

- **material**: Does the study collect samples, such as blood or tissue? Yes, samples and data / No, only data
- **boxes**: Could the study benefit the participant directly, as when it tests a treatment? Then the form must ask for permission with yes/no boxes. Yes: ask for permission with yes/no boxes / No: leave the boxes out _(follows the choice benefit)_
- **saved**: Might the study team use samples or data that can still be linked to the person in later studies? Yes / No
- **access**: Who can get the data from the repository? Anyone (open access) / Only researchers with permission (closed or restricted access)
- **deidentified**: Are samples or data shared without names, such as with a code only? Yes / No
- **identifiable**: May other researchers also get samples or data with the person's identity? Yes / No
- **genomic**: Does the study fall under the NIH Genomic Data Sharing policy, and does it create genomic summary results? No / Yes, and the results are not sensitive / Yes, and the results are sensitive
- **anonymized**: Might samples or data be used or shared after every link to the person is removed? Yes, or the data goes into NIH's BTRIS database / No, never

#### PAYMENT

The section finder is asked:

- Are participants paid or reimbursed, and what does taking part cost them?

The template's own text, put in by code:

- **partial**: 17 words _(only if payment is paid)_

Choices:

- **payment**: Are participants paid for taking part? No / Yes
- **tax**: Could one person get $2,000 or more in a calendar year? No / Yes _(only if payment is paid)_

The writer is told:

- **amount**: Say what kind of payment the reader gets, how much, for what and when. One to three statements. _(only if payment is paid)_

The writer and the checker both get:

- **amount**: If participants are paid, does the section give the kind, the amount and the time of the payment? Not applicable without payment. If the protocol does not say, a blank: kind, amount and time of the payment.

#### COSTS

What belongs in it: Only costs for the reader and costs that are paid back. Payment for taking part belongs in the section 'Payment'.

The section finder is asked:

- Are participants paid or reimbursed, and what does taking part cost them?

The writer is told:

- **costs**: Say which study drugs, tests or procedures are free for the reader, what the reader or an insurance company may have to pay, and whether travel or similar costs are paid back. One to three statements.

The writer and the checker both get:

- **costs**: Does the section say what is free and what the reader may have to pay? If the protocol does not say, a blank: what is free for participants and what they or their insurance may have to pay.

#### CONFLICT OF INTEREST

The template's own text, put in by code:

- **conflict**: 1 words

#### WHAT WILL HAPPEN TO THE RESULTS OF THE RESEARCH STUDY?

The template's own text, put in by code:

- **published**: 30 words

Choices:

- **registered**: Is the study registered on ClinicalTrials.gov? Yes / No _(a person decides)_

#### CONFIDENTIALITY PROTECTIONS PROVIDED IN THIS STUDY

The section finder is asked:

- Is the study drug or device approved by the FDA, and for what use?

The template's own text, put in by code:

- **private**: 35 words
- **groups**: 27 words
- **laws**: 80 words
- **exceptions**: 55 words _(only if domestic is yes)_
- **certificate_end**: 41 words _(only if domestic is yes)_

Choices:

- **company**: Does a company make or supply the study drug or device? Yes / No, or the study has no drug or device
- **domestic**: Is this site in the United States? Yes / No: leave this part out _(a person decides)_
- **privacy_act**: Does this site send data that can identify people to NIH? Yes / No: leave this part out _(a person decides)_

#### RESEARCH-RELATED INJURIES

The section finder is asked:

- Who pays for medical care if a participant is injured by the study?

The template's own text, put in by code:

- **rights**: 53 words

Choices:

- **sponsor_pays**: Will the study sponsors pay for medical treatment of an injury from the study? Yes / No

#### PROBLEMS OR QUESTIONS

The template's own text, put in by code:

- **questions**: 56 words

#### CONSENT DOCUMENT

The template's own text, put in by code:

- **copy**: 16 words
