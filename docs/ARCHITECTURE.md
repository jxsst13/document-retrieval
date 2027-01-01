# Architecture

Which parts there are, what each one is responsible for, and how they fit together. What they do step by step is in [Design](DESIGN.md),
and why in [Decisions](DECISIONS.md).

## Overview

```mermaid
flowchart TB
    person([Person, in the browser]) --> app
    subgraph local [Your computer]
        app[Web app<br>page, uploads, jobs]
        ask[Ask questions<br>evidence and answer]
        consent[Consent form app<br>drafts, edits, download]
        drafting[Drafting<br>write, check, revise, export]
        finder[Finder<br>question to evidence]
        models[Models<br>one interface per kind]
        parser[Document Parser<br>PDF or Word to JSON]
        data[📁 Files in workspace/<br>documents, replies, drafts]
        config[Settings, questions,<br>templates, rules]
        app --> parser
        app --> ask
        app --> consent
        ask --> finder
        consent --> drafting
        drafting --> finder
        drafting --> models
        finder --> models
        app <--> data
        ask <--> data
        consent <--> data
        config -.-> app
    end
    models --> services([Gemini, Claude, OpenAI, Microsoft])
```

**Ask questions** goes straight to the finder. **Consent forms** go through drafting, which uses the same finder. Asking has no folder of its own: its
addresses are in `web/`, and the finder also writes the answer. There is no database, only files.

There are five layers, each in its own folder, and each one uses only those below it:

1. **The app in the browser** (`web/`) handles uploads, searches and the page. It holds no knowledge of how evidence is found, and adds the consent form app to itself.
2. **The consent form app** (`consent_form/`) handles the saved drafts, the person's edits and the download. The code that is only for consent forms is here, except a few lines named below.
3. **Drafting** (`drafting/`) turns a source document and a template into a checked draft. It asks the finder for evidence. The finder does not know that drafting exists.
4. **The finder** (`finding/`) turns a question into evidence from one document. It works without the app and without drafting, from Python or a script.
5. **Models** (`models/`) sends requests to the AI models, keeps to their rate limits and saves the replies. It knows nothing about documents or forms.

Shared by several layers: the settings, which build the models that `settings.toml` names, and the workspace, which keeps the documents and runs the jobs.

### A second app

Another kind of document, such as one written from research papers, would be a folder beside `consent_form/`, with its own rules file and templates.
It can use drafting, the finder, the models and the workspace as they are. Three places still know only consent forms and would need a change then:
`web/routes.py` and `web/page.html`, which add the consent form app by name, and `templates/`, where every file is offered as a consent form.

## Principles

- **A fixed number of steps.** No agent decides what comes next. Retries and revisions are limited, so nothing can run forever.
- **Models return keys, code looks things up.** Passage and sentence numbers are checked against the document. Headings, pages and quotes are never taken from a model.
- **What may change is data.** Models, questions, templates and rules are TOML files. They are read again when used, so an edit works without a restart.
- **Every reply is saved** under a hash of everything that was sent. The same request is never paid for twice, and a run that stopped goes on where it was.
- **The document is material, not instructions.** The prompts tell the models so, because a document could contain text that looks like a command.

## Where things are

This is the only place in the documentation that lists the source files. When a file moves, change it here.

```
src/groundeddraft/
  settings.py      reads settings.toml and builds the models it names
  workspace.py     saves and loads documents, runs the background jobs
  web/             the app in the browser
    app.py           starts the app; --check tests the connection to every model
    routes.py        the addresses for documents, evidence and jobs
    page.html        the page, without outside scripts
  consent_form/    the consent form app
    routes.py        the addresses for drafts
    drafts.py        saves and loads drafts, and makes the drafter
    edits.py         a person's edits to a draft, and when a section counts as approved
    page.js          the consent form part of the page. web/routes.py puts it into page.html
  drafting/        source document and template to a checked draft
    drafter.py       the steps in order; read this first
    checker.py       checks one section. Never writes, and does not know who wrote the text
    rules.py         rule files to prompts
    template.py      reads a template
    layout.py        what stands in a section and in which order, for the page and the Word file
    text.py          sentences, numbers, times, reading level
    word.py          the review copy and the clean copy
    overview.py      writes rules/README.md
  finding/         document and question to evidence
    finder.py        the steps in order, and the answer; read this first
    passages.py      Document Parser's JSON to numbered passages
    packing.py       passages to requests that fit the model's size limit
  models/          calls to the AI models
    decision.py      decision models: Gemini, Microsoft, OpenAI, Strands; checks their replies
    llms.py          LLMs: Claude, Gemini, OpenAI and its format; counts tokens for the cost
    cache.py         saved replies, and one shared object per model
    http.py          one way to call a model: rate limit, limited retries, clear errors

settings.toml      models, sizes, thresholds, prices
use_cases/         ready-made questions for the app
templates/         one file per form: headings, fixed wording, questions, rules of each section
rules/             rules for every document and for every consent form
experiments/       scripts that measure; the app does not need them
data/              your own test documents, for the experiments only. Not in git
results/           saved output of the experiments
tests/             one test file for each source file, in the same folders; need no key and ask no model
```

## Where data is kept

Each document has its own folder in `workspace/`, named by a hash of the file, so the same file is read only once.

| In `workspace/<document>/` | Holds |
|---|---|
| `source.pdf` or `source.docx` | the file you uploaded |
| `parsed.json` | Document Parser's output |
| `about.json` | name, pages, sections, warnings |
| `cache/` | every model reply about this document |
| `consent/` | drafts with your edits. Drafting again adds a file and keeps the older ones |

Running jobs are kept in memory only. After a restart, start the job again: finished steps come from the cache.

## Interfaces

**Models.** Another provider is a class with one method, next to the others of its kind, and its name in `PROVIDERS` there:

| Kind | Call |
|---|---|
| Decision model | `scorer(text, {key: yes/no question})` returns `{key: probability of yes}` |
| LLM | `llm(system, prompt, schema)` returns a dict that follows the schema |

**Web app.** Anything that takes long returns a job number, and the page asks `/api/jobs/{job}` for progress, result and cost.

| Path under `/api` | Does |
|---|---|
| `options` | models, use cases, templates and documents for the page |
| `documents`, `documents/{doc}` | upload and remove |
| `documents/{doc}/pages/{number}` | a PDF page as an image |
| `documents/{doc}/find`, `.../answer` | evidence and answer |
| `documents/{doc}/consent/draft` | a new draft |
| `documents/{doc}/consent`, `.../fields`, `.../{section}`, `.../{section}/check` | read, edit and check the newest draft |
| `documents/{doc}/consent/word` | the review copy or the clean copy |

**Python.** `Finder` and `Drafter`, see the [user guide](USAGE.md#use-it-from-python).

## Security and privacy

- The app listens on `127.0.0.1` only and answers only to that name or `localhost`. Changing requests need a header that other websites cannot send.
- The page may not load anything from outside.
- Uploaded files are read in a separate process with a limit of 5 minutes and 2 GB.
- Keys come from environment variables. They are never saved, and error messages never show them.
- The text of a document leaves your computer, to the models you choose. Only Strands runs locally, and only as a decision model.
- There are no user accounts. The app is made for one person on one computer, not for a server.

## When something fails

| What | Then |
|---|---|
| A service is busy or the connection breaks | tries again, a limited number of times |
| A request is too long for the decision model | it is halved and sent again |
| The LLM cannot judge the unsure passages | the evidence stands, and the app says so |
| A reply has missing or made-up keys | made-up citations are dropped. A reply without the expected form stops the step with an error |
| A scanned document without text | refused, with the advice to run text recognition first |
