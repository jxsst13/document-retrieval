# Grounded Draft

Finds what **one** document says about your questions, and drafts new documents from it. Every statement points to the passage behind it.
Its first use is informed consent forms, drafted from a clinical study protocol and ready for a person to review.

It reads PDF and Word files through [Document Parser](https://github.com/jxsst13/document-parser) and runs as a small web app on your own computer.

## Why use it

- **You can check everything.** Each passage comes with its section, page and probability, and each statement with the passages behind it.
  For PDFs the page opens beside it with the passage marked.
- **The whole document is searched.** A model rates every passage for each question, so facts under an unexpected heading can be found too.
  Only the relevant passages go to the model that writes.
- **Results are saved.** Ask the same question again with the same settings and you get the saved result. A fresh run can differ, because language
  models do not always answer the same way. In our tests two runs shared 96% of
  the passages picked. The wording of a draft and the checker's notes vary more.
- **Models cannot invent a source.** They return passage numbers, code checks the numbers, and quotes and pages are copied from the document.
- **No index to build.** There is no vector database. Models, size limits and thresholds are lines in a settings file.

## See it work

**Find evidence.** Pick a question, click a passage, and the page opens with the passage marked. Every sentence of the answer links to its source.

![Recording: a question about confidentiality, the passages found, and the protocol page with one of them marked](docs/images/find-evidence.gif)

**Draft a consent form.** What needs a decision is in yellow. Here the checker caught a mistake. Click the source, compare, and correct the sentence.

![Recording: a note from the checker in the procedures section, the protocol page behind the sentence, and the corrected sentence](docs/images/review-consent-form.gif)

**Review it in Word.** Click a comment to see which sentence it is about. Green is a note from the checker, purple is the protocol's own words.

![The Word review copy with a comment from the checker selected and its sentence highlighted](docs/images/word-review-copy.png)

<sub>Example: the public protocol of [NCT06030206](https://clinicaltrials.gov/study/NCT06030206), a study of a website about lung transplant. The recordings use saved
replies. A first search takes a minute or more, and a first draft from several minutes to 40 or more, depending on the models. The Word file is shown in LibreOffice with smaller comment text. Colors differ in Word.</sub>

## What it does

| | You give | You get |
|---|---|---|
| **Find evidence** | a document and questions, your own or from a ready-made set | the passages that answer them, those it is unsure about, and a short answer with its sources |
| **Draft a consent form** | a study protocol | all 21 sections of NIH's model consent for lead sites as a Word file, with the protocol's own words as comments and a marked blank for what the protocol does not say |

```mermaid
flowchart LR
    A[PDF or Word] --> B[Numbered passages]
    B --> C[Decision model<br>rates every passage]
    C --> D[LLM decides<br>the unsure ones]
    D --> E[Evidence and answer]
    D --> F[Consent form:<br>draft, check, revise]
    F --> G[A person reviews] --> H[Word file]
```

## How well it works

| Measured on | Result |
|---|---|
| Finding passages: five public documents, 20 questions | 97% of the needed passages found, with 6.5 related and 0.8 irrelevant ones per question |
| Checking a draft: 31 mistakes planted in a correct consent form | 28 caught, 3 unclear, 0 missed |
| Drafting: five protocols never seen while building | $0.26 to $1.03 per form, and 4 to 16 notes that a person must deal with |

These are small tests. Claude wrote the answer keys and compared the drafts with the consent forms really used. No person has reviewed either.
The details and the models used are in [Experiments](docs/EXPERIMENTS.md).

## Good at, and not good at

**Works well for**

- long, structured documents, such as study protocols and research papers
- questions where a missed passage matters more than speed
- facts that the document states: doses, visits, numbers of people, length of the study

**Limits**

- **One document at a time.** It does not search a collection.
- **No scanned documents.** They need text recognition (OCR) first.
- **The wording of a question matters.** A rewording found 76% where the plain question found 94%. Test a question before you rely on it.
- **A consent form draft is only a first draft.** It needs review by a person and then the IRB. Look hardest at:
  - *Risks.* A protocol often leaves out the known side effects of approved drugs and standard procedures. The draft then leaves them out too, usually with a note.
  - *Benefits.* A draft can sound more hopeful than the form a study really used, and no note says so.
  - *Payment, costs and contacts.* Protocols rarely give them, so they stay blank.
- **One form for everyone.** A protocol with several phases or groups gives one mixed form.
- **The text of the document goes to the models you choose.** Google uses content sent through its free tier to improve its products, so send only public documents that way.

## Quick start

You need [uv](https://docs.astral.sh/uv/getting-started/installation/), which also gets the right Python, and access to the two default models.

```
export GEMINI_API_KEY="..."      # Gemini rates the passages
ant auth login                   # Claude decides and writes. Or set ANTHROPIC_API_KEY
uv run groundeddraft --check    # asks every model one tiny question and says which ones work
uv run groundeddraft            # then open http://127.0.0.1:8080
```

`--check` also tries the models you have not set up, so some lines will say FAILED. Only the two you use must work.
Microsoft, OpenAI and local models work too: see the [user guide](docs/USAGE.md#choose-the-models).

## Documentation

| Read | To find out |
|---|---|
| [User guide](docs/USAGE.md) | how to use the app, choose models, add questions or templates, compare models, and call it from Python |
| [Architecture](docs/ARCHITECTURE.md) | which parts there are, how they fit together, where data is kept, and where to extend it |
| [Design](docs/DESIGN.md) | how the two workflows work, step by step, and which rules they follow |
| [All rules](rules/README.md) | every rule for drafting and checking, word for word. Made from the rule files |
| [Decisions](docs/DECISIONS.md) | what was chosen, what was rejected, and why |
| [Experiments](docs/EXPERIMENTS.md) | the measurements behind the decisions, their limits, and how to run them again |
