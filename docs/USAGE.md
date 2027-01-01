# User guide

How to run and change the app. What happens inside is in [Design](DESIGN.md). All commands run in the repository's main folder.

- [Find evidence](#find-evidence)
- [Draft a consent form](#draft-a-consent-form)
- [Choose the models](#choose-the-models)
- [Add questions, templates and rules](#add-questions-templates-and-rules)
- [Compare models on your own documents](#compare-models-on-your-own-documents)
- [Use it from Python](#use-it-from-python)
- [Tests and updates](#tests-and-updates)

## Find evidence

1. Start the app with `uv run groundeddraft` and open http://127.0.0.1:8080.
2. Add a PDF or Word file of up to 100 MB. It appears under **Your documents**, with what is left to do. Click the app's name to come back there.
3. Press **Ask questions**, then pick a question or write your own. **Ask all** asks every ready-made question at once.

The answer comes first, and every sentence links to its page, which opens beside it with the passage marked. Below it are the passages.
Click one for its full text and its probability. The passages that the app was unsure about, or judged not relevant, are at the end.

![The answer to a question with its page links, beside the protocol page with the cited passage marked](images/evidence.png)

Documents and results are kept in `workspace/`. **Remove** deletes a document with everything saved about it.

**The text of the document goes to the models you choose.** Google uses content sent through its free tier to improve its products
([pricing](https://aistudio.google.com/docs/pricing)), so send only public documents that way.

Other folders, settings files and ports: `uv run groundeddraft --help`.

## Draft a consent form

1. Press **Draft a consent form** beside the protocol. The app reads from the protocol who the patients are, or you describe them yourself.
2. Read the **whole form**. Yellow marks are the points to settle: notes from the checker, and choices between the template's texts.
   **Start with the points** leads from one to the next, or click any text to open its section.
3. Settle each point: edit the sentence, keep it as it is, or confirm the app's choice. Click any sentence to change it. Edits save when you leave the sentence.
4. Type names, telephone numbers and local wording once under **Site details**. It asks only for what this form uses, and you can do it at any time.
5. **Check again** runs the same checks on your own edits and never rewrites them.
6. Approve each section, then download the Word file:
   - The **review copy** is always available. It has the protocol's words, section and page as Word comments. Text that the app wrote or picked is on
     blue, blanks are on yellow, and the template's own words have no color.
   - The **clean copy** opens when every section is approved.

**Draft again**, under **Download Word**, starts a new draft without your edits. The older one stays in the workspace folder.

![A drafted sentence, its source in the protocol, and a note from the checker in yellow](images/consent-form.png)

Every draft needs review by a person and then the IRB.

Every finished step is saved, so if a run stops, draft again with the same settings and it goes on from there. The app shows what the LLMs cost for
each run, from the prices in `settings.toml`. The decision model is not included.

Without the app: `uv run experiments/consent_draft.py data/NCT04973696.json my-draft` drafts the form of one parsed protocol and saves both Word copies.
The files in `data` are not in git: [get them first](EXPERIMENTS.md#get-the-data), or use the JSON that Document Parser makes of your own protocol.

## Choose the models

Two kinds of model work together. The **decision model** gives each passage a probability, and the **LLM** decides the unsure passages and writes.
Both are chosen under `[use]` in [`settings.toml`](../settings.toml). **Settings** in the app changes model, size and thresholds for this browser.

| Provider | Decision model | LLM | Key | Tried with the real service |
|---|---|---|---|---|
| `gemini` | default | yes | `GEMINI_API_KEY` | yes, both |
| `anthropic` | | default | `ant auth login` ([setup](https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart)) or `ANTHROPIC_API_KEY` | yes, for drafting and checking |
| `openai` | yes | yes, also for any service with OpenAI's format | `OPENAI_API_KEY` | yes, both |
| `microsoft` | yes | | `AZURE_API_KEY` and `AZURE_DECISION_ENDPOINT` | no, only with stand-ins |
| `strands` | yes, runs on your computer | | none | yes, in the experiments |

- Keys are read from environment variables only. Never put one in a file.
- For Microsoft, set `AZURE_DECISION_ENDPOINT="https://YOUR-RESOURCE.services.ai.azure.com"` and put the name of your deployment in `settings.toml`.
- For Strands, start the app with `uv run --with strands-decider groundeddraft`.
- `max_input_tokens` is the most to send in one request. A longer document is sent in parts.

Under `[drafting]` you choose the writer, the checker, the reading grade and the number of revisions. By default the LLM under `[use]` both writes and
checks. The tested drafts of the ten public studies used GPT-6 Luna to find and write, and GPT-6.1 Sol to check:
[why](DECISIONS.md#17-a-small-model-writes-a-stronger-one-checks).

## Add questions, templates and rules

| To add | Do this |
|---|---|
| a use case | copy a file in [`use_cases/`](../use_cases) and change its questions |
| another sponsor's or IRB's form | copy [`templates/nih-lead-site.toml`](../templates/nih-lead-site.toml) and change its wording, questions and rules. Its first lines explain the format |
| a rule for every consent form | edit [`rules/consent-form.toml`](../rules/consent-form.toml) |
| a rule for every kind of document | edit [`rules/common.toml`](../rules/common.toml) |
| another kind of document | add its own file in `rules/` and a template. The app's screen for drafts is made for consent forms only so far, see [what is shared](ARCHITECTURE.md#a-second-app) |

After a change of a rule or template, run `uv run python -m groundeddraft.drafting.overview`. It rewrites [the page that lists all rules](../rules/README.md),
and a test fails if that page is out of date.

**Test a question before you rely on it.** Plain, short questions worked best. See [the wording experiment](EXPERIMENTS.md#5-size-of-the-window-and-wording-of-the-question).

## Compare models on your own documents

```
uv run experiments/compare.py gemini-small-window+sonnet microsoft+sonnet microsoft+haiku
```

runs each pair on the five documents in `data/tests` ([get them first](EXPERIMENTS.md#get-the-data)) and prints, per option, the share of needed passages found, related and irrelevant
passages, same picks when run again (`--runs 3`), requests, tokens and time. Sizes and thresholds compare the same way
(`microsoft@12000:0.4+sonnet`). `--passages my.pdf` prints a document's numbered passages, to write a test of your own. See `--help`.

## Use it from Python

```python
from document_parser import parse
from groundeddraft.finding.finder import Finder
from groundeddraft.settings import load

doc = parse("protocol.pdf").to_dict()
finder = Finder.from_settings(load("settings.toml"), cache="cache")
found = finder.find(doc, {"risks": "What risks, side effects or discomforts could participants face?"})
answer = finder.answer(doc, found["questions"]["risks"]["question"], found["questions"]["risks"])
```

## Tests and updates

`uv run pytest` runs the tests. They need no key and ask no model.

`uv.lock` pins every package, and Document Parser to one commit. To take a newer one: `uv lock --upgrade-package document-parser`.
