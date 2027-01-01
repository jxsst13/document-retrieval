# Design

How the two workflows work, step by step, and which rules they follow. Which file does what is in [Architecture](ARCHITECTURE.md), and why it was
built this way in [Decisions](DECISIONS.md).

- [Terms](#terms)
- [Workflow 1: find evidence](#workflow-1-find-evidence)
- [Workflow 2: draft a consent form](#workflow-2-draft-a-consent-form)
- [Rules](#rules)

## Terms

| Term | Meaning |
|---|---|
| Passage | a piece of the document of up to 1,200 characters, within one section, with a number |
| Decision model | answers yes/no questions with a probability, and writes no text |
| LLM | an ordinary language model. It decides unsure passages and writes |
| Evidence | the passages that a complete answer needs |
| Statement | one to three sentences of a draft on one point, with the keys of the sentences behind it |
| Blank | a marked gap for a fact that the protocol does not give |
| Note | a problem that the checker found, for the person who reviews |

## Workflow 1: find evidence

```mermaid
flowchart LR
    cut[1 Cut] --> rate[2 Rate] --> sort{3 Sort}
    sort -->|0.5 or more| evidence[Evidence]
    sort -->|0.1 to 0.5| llm[4 LLM decides]
    sort -->|below 0.1| no[Rejected]
    llm -->|yes| evidence
    llm -->|no| unsure[Listed as unsure]
    evidence --> answer[5 Answer]
```

1. **Cut.** The document becomes numbered passages of up to 1,200 characters that never cross a section. The list of references is left out. A table that is cut
   repeats its caption and header row.
2. **Rate.** The decision model gets one yes/no question per passage and question:

   > Does passage [57] state a fact that a complete answer to this question needs: ... Yes only if the answer would miss something without this passage. Sharing
   > the topic is not enough.

   Your question goes in word for word. If text and questions are over the model's size limit, the passages go in several requests, cut between
   sections where possible. If a model still says "too long", that request is halved.
3. **Sort.** A probability of 0.5 or more is evidence, below 0.1 is rejected.
4. **Decide.** The LLM judges the passages in between, each with its neighbours in the same section. Yes makes them evidence, no leaves them
   listed as unsure. If the LLM fails, the evidence stands and the app says so.
5. **Answer.** The LLM writes short statements from the evidence only, each with the passages behind it, and says what is missing.

Code checks each reply: every passage number asked for, none made up, probabilities from 0 to 1 and not all zero. Headings and pages come from the document.

The question in step 2 and both thresholds can differ per decision model, because each model reads the same question differently. They are in
[`settings.toml`](../settings.toml).

## Workflow 2: draft a consent form

```mermaid
flowchart LR
    who[Who is it for?] --> find[Find evidence<br>per section] --> choose[Choose ready-<br>made texts] --> draft[1 Draft]
    draft --> check[2 Check]
    check -->|problems, at most<br>2 times| revise[3 Revise]
    revise --> check
    check --> review[4 Review<br>by a person] --> word[Word file]
```

The form is for the study's patients, or its healthy volunteers if there are no patients. Other groups, such as staff who are interviewed, are left out.

### Where the text comes from

The app fills in all 21 sections of NIH's model consent for lead sites. The text comes from three places:

| From | What | Who decides |
|---|---|---|
| The template | NIH's own wording. Code puts it in, and nobody can change it in the app | where NIH offers several texts, an LLM picks one from the protocol, with the page that shows it, and you confirm it. If the protocol does not say, you choose |
| The protocol | 12 sections with parts written by the LLM: key information, purpose, procedures, duration, number of people, risks, benefits, other options, results given back, early withdrawal, payment, costs | you review every statement |
| The site | names, telephone numbers, the IRB, local wording. Typed once, used everywhere | you. What is empty stays a marked blank |

### Before drafting

- **Who is it for?** The LLM reads from the protocol who the patients are, and the study's title. The title counts only if it stands in the protocol word for word.
- **Find evidence.** The section finder answers the template's questions for each section. For risks, the writer also reads the passages left as unsure.
- **Choose ready-made texts.** The LLM picks an option only if it can name a sentence that shows it. Otherwise the choice stays open for the person. A choice
  that depends on an earlier one follows it, so that the form does not contradict itself.

Sections that do not build on each other are written at the same time. Key information comes first in the form but is written last, from the
passages that the other sections cite.

### 1. Draft

The LLM writes statements, each with the keys of the protocol sentences behind it. Code drops keys that do not exist and puts in the template's own wording.
What the protocol does not say becomes a marked blank, never a guess.

### 2. Check

The checker is separate from the writer. It gets text, evidence and rules, does not know who wrote the text, and returns notes. It never rewrites.

**Code** checks what can be decided without a model:

| Check | Finds |
|---|---|
| citation | a statement without a source |
| leftover | brackets, "TBD" or other unfilled template text |
| number | a number or time that is not in the cited sentences or the headings above them |
| empty | a part without text that is not optional |
| wording | changed template wording |
| source | text about the protocol instead of to the reader, such as "The protocol does not say ..." |
| fragment | a later statement that only continues the template's fixed beginning |
| reading | a section that is harder to read than the aim, school grade 8 |

**An LLM** judges what needs understanding:

- **Accuracy:** do the cited sentences support the whole statement? If better sentences exist, they are added to its citations.
- **The section's rules:** each is a yes/no question, answered met, not met or not applicable.
- **Left out:** facts that belong in the section and matter for the decision, but that no statement gives.
- **Repeats:** statements that tell the reader nothing new.

Each note says what to do in at most 25 words and is sorted into **must fix** or **nice to have**. Reading level, repeats and blanks that do not seem to apply are never "must fix".

### 3. Revise

Only statements with problems are rewritten, two times at most, and everything is checked again after each time. The round with the fewest problems that
must be fixed is kept, and of equals the latest. What is still wrong stays listed for the person.

### 4. Review and export

A person edits, fills in blanks, confirms choices, and fixes or accepts every "must fix" note. Only then can a section be approved, and the clean copy
opens when all are approved. In the Word review copy, code copies the protocol's words into the comments. No model does.

## Rules

Every rule is listed word for word, by step, in [`rules/README.md`](../rules/README.md). That page is made from the files below, so it is always the current state.
The main ideas:

| Step | Main rules |
|---|---|
| Write | Use only what the passages say, and only about the reader's own group. Say "you" and "we". Aim for school grade 8. Keep numbers, times and conditions exact: accuracy comes before simplicity. Say each thing once |
| Tone | Never make a risk sound smaller or a benefit surer than the protocol does. Be tactful about death, but state it where it is a risk |
| Choose | Do not go by what is usual. If the protocol does not show it, leave the choice to the person |
| Check | Plain rewording is fine. A different number, time, condition or degree of certainty is not. If unsure whether a note must be fixed, it must |
| Revise | Change only what has a problem. The writer may disagree and keep a statement |

Rules are data, in three layers:

| File | Holds |
|---|---|
| [`rules/common.toml`](../rules/common.toml) | rules for every kind of document: style, accuracy, checking, revising |
| [`rules/consent-form.toml`](../rules/consent-form.toml) | rules for every consent form: who the reader is, how to speak to them, never play down a risk |
| [`templates/nih-lead-site.toml`](../templates/nih-lead-site.toml) | one form: headings, fixed wording, questions, and the rules of each section |

The code holds the steps themselves and the checks that need no model. No rule for consent forms is in the code. How to change a rule is in the
[user guide](USAGE.md#add-questions-templates-and-rules).

How well the checks catch mistakes is in [Experiments](EXPERIMENTS.md#6-checking-drafts-planted-mistakes), and so is what is known to go
wrong with the [drafts](EXPERIMENTS.md#7-drafting-consent-forms).
