# Document retrieval

Finds the passages of **one** document that answer a question, and writes an answer in which every statement points to its passage.
From a study protocol it can also [draft a consent form](#draft-a-consent-form). No vector search and no agent. Works on the JSON of [Document Parser](https://github.com/jxsst13/document-parser). The first use is
writing informed consent forms from clinical study protocols.

## Run the app

Needs [uv](https://docs.astral.sh/uv/getting-started/installation/), which also gets the right Python. In this folder:

```
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
export AZURE_DECISION_ENDPOINT="https://YOUR-RESOURCE.services.ai.azure.com"
export AZURE_API_KEY="..."          # and GEMINI_API_KEY to use Gemini
uv run section-finder --check   # asks each model one tiny question and says which ones work
uv run section-finder               # then open http://127.0.0.1:8080
```

Upload a PDF or Word file, pick a use case and its questions or write your own, and press Find evidence. Each passage shows its section,
page, probability and who decided. For PDFs the page opens beside it with the passage marked.

The app runs on your own computer and only answers to it. Documents and results are kept in `workspace/`; Remove deletes a document with
everything saved about it. **The text of the document goes to the models you choose.** Google uses content sent through its free tier to
improve its products, so send only public documents that way.

## How it works

1. **Cut.** The document becomes numbered passages of up to 1,200 characters that never cross a section.
2. **Ask the decision model** one yes/no question per passage and question: "Does passage [57] state a fact that a complete answer to this
   question needs: ...". Your question goes in word for word. If text and questions are over the model's size limit, the passages go in several requests, cut between
   sections where possible. If a model still says "too long", that request is halved.
3. **Sort.** 0.5 or more is evidence, below 0.1 is rejected.
4. **Ask the LLM** about the passages in between, each with its neighbours in the same section. Yes makes them evidence, no leaves them
   listed as unsure. If the LLM fails, the evidence stands and the app says so.
5. **Answer**, only from the evidence, with the passages behind each statement.

Models return passage numbers only. Code checks each reply: every number asked for, none made up, probabilities from 0 to 1 and not all zero.
Headings and pages come from the document. The number of steps is fixed, and retries are limited, so nothing can loop. Replies are saved, so
the same question with the same models and settings gives the same result.

## Draft a consent form

In the app, choose a protocol, press **Consent form**, and draft it. The form is for the study's patients:
the app reads from the protocol who they are, and leaves out other groups, such as staff who are interviewed. It fills in all 21 sections of
NIH's model consent for lead sites. Every draft needs review by a person and then the IRB. The text comes from three places:

| From | What | Who decides |
|---|---|---|
| The template | NIH's own wording. Code puts it in, and nobody can change it in the app | where NIH offers several texts, an LLM picks one from the protocol, with the page that shows it, and you confirm it. If the protocol does not say, you choose |
| The protocol | 12 sections with parts written by the LLM: key information, purpose, procedures, duration, number of people, risks, benefits, other options, results given back, early withdrawal, payment, costs | you review every statement |
| The site | names, telephone numbers, the IRB, local wording. Typed once under **Site details**, used everywhere | you. What is empty stays a marked blank |

Key information comes first in the form but is written last, from the passages that the other sections cite.
Only purpose, procedures and risks were tested with planted mistakes. The rules of the other sections are first versions.

1. **Find.** The section finder answers the template's questions. For risks, the writer also reads the passages left as unsure.
2. **Write.** An LLM drafts statements, each with the keys of the protocol sentences behind it. Code puts in the template's own wording.
3. **Check.** The checker is separate (`drafting/checker.py`): it gets text, evidence and rules, and returns problems. Code checks citations,
   numbers and times, leftover brackets, the template's wording, repeats and reading level. An LLM judges accuracy, the template's rules and
   what was left out. "Check again" runs the same checks on your own edits and never rewrites them.
4. **Revise.** Only statements with problems are rewritten, two times at most, and everything is checked again. The latest
   round with the fewest serious problems is kept, and the rest is shown to you. What the protocol does not say becomes a marked blank.
5. **Export.** The review copy has the protocol's words, section and page as Word comments. Text the app wrote or picked is on blue, blanks are on yellow, and the template's own words have no color. Code copies the quotes, no model does. The clean
   copy opens when every section is approved, which needs every note from the checker to be dealt with.

**Package inserts.** A protocol often leaves out the known risks of approved drugs. Add their package inserts next to the protocol (PDF or Word) and the risks
section reads them too: the serious risks and the common side effects, only for what the study uses. Every sentence still shows the document and the page it
comes from. The questions are `[[section.other_question]]` in the template, and the rules are `others` in `rules/`. Without an insert, all requests stay as before.

### Where the rules are

**[`rules/README.md`](rules/README.md) lists every rule by step: draft, check, revise, review.** It is made from these files:

| File | Holds |
|---|---|
| `rules/common.toml` | rules for every kind of document: style, accuracy, checking, revising |
| `rules/consent-form.toml` | rules for every consent form: who the reader is, how to speak to them, never play down a risk |
| `templates/nih-lead-site.toml` | one form: headings, fixed wording, questions, and the rules of each section |
| `src/docretrieval/drafting/layout.py` | puts ready-made text, choices, site details and written parts in order, for the page and the Word file |
| `src/docretrieval/drafting/` | the steps themselves, and the checks that need no model. No rule for consent forms is in the code |

After a change, run `uv run python -m docretrieval.drafting.overview`; a test fails if the page is out of date. Another kind of document
needs its own file in `rules/` and a template. The app's screen is made for consent forms only so far.

Each template is one file in `templates/`, with its wording, questions and rules. Copy one to add a sponsor's or IRB's own. Under `[drafting]`
in `settings.toml` you choose the writer, the checker, the reading grade and the number of revisions.

Every finished step is saved, so if a run stops, draft again with the same settings and it goes on from there. The app shows what Claude cost
for each run, from the prices in `settings.toml`.

`uv run experiments/consent_draft.py` drafts without the app (`--others` takes package inserts), and `uv run experiments/consent_checker.py sonnet` plants 22 mistakes (31 in other sections with `--study anakinra`) and counts
how many the checker catches. Results: `results/consent`. Drafts of five public studies: `results/consent/set`.

Google's small Flash-Lite model caught 19 of 22 planted mistakes and made 6 complaints about text meant to be correct. An earlier version of
the test with Claude Sonnet 5.6 is in `results/consent/checker-sonnet-first-text.md`: it noticed much more than Flash-Lite, and most of its
complaints were right, so the test text was completed. In the saved sample draft, Flash-Lite wrote, and did not catch, that the grip test is
for an injured "upper arm or leg"; the protocol says upper extremity, so arm. Use a stronger model for writing and checking.

## Change models, sizes and questions

- **`settings.toml`**: one block per model with its provider, name and `max_input_tokens`, the most to send at once. Also the thresholds and
  the wrapper sentence. The app's "Models and sizes" panel can change model, size and thresholds for one search.
  Decision models: `gemini`, `microsoft`, `openai`, `strands`. LLMs: `anthropic`, `gemini`, and `openai` for any service with OpenAI's format.
- **`use_cases/`**: one file per use case with its questions. Copy one to make another.
- **Another provider**: a class with one method in `scorers.py` or `llms.py`, and its name in `PROVIDERS`.

## Compare models

```
uv run experiments/compare.py gemini-small-window+sonnet microsoft+sonnet microsoft+haiku
```

runs each pair on the five documents in `data/tests` and prints, per option, the share of needed passages found, related and irrelevant
passages, same picks when run again (`--runs 3`), requests, tokens and time. Sizes and thresholds compare the same way
(`microsoft@12000:0.4+sonnet`). `--passages my.pdf` prints a document's numbered passages, to write a test of your own. See `--help`.

In Python:

```python
from document_parser import parse
from docretrieval.finder import Finder
from docretrieval.settings import load

doc = parse("protocol.pdf").to_dict()
finder = Finder.from_settings(load("settings.toml"), cache="cache")
found = finder.find(doc, {"risks": "What risks, side effects or discomforts could participants face?"})
answer = finder.answer(doc, found["questions"]["risks"]["question"], found["questions"]["risks"])
```

What has been tested live: Gemini as decision model and as LLM. Microsoft's model and Claude's API have been tested with stand-ins only,
because this was built without access to them. Tests: `uv run pytest`.

`uv.lock` pins every package, and Document Parser to one commit. To take a newer one: `uv lock --upgrade-package document-parser`.

# Experiments

## Small window and wording

**A 32,000-token window costs nothing here** (`results/window.txt`). Gemini held to that size found 97% of the needed passages with 1.6
irrelevant ones per question; with the whole document it was 95% and 1.6. Four of the five documents fit in one or two parts, so a much
longer protocol may behave differently. All four questions in one request found the same with less than half the tokens, but then a
question's result depends on which others are asked with it, so the default is one question per request.

**Wording matters more than anything else we tried** (`results/wording.txt`). On the three protocols, the plain questions found 94% of the
needed passages and longer rewordings of the same questions 76%, or 85% even with the unsure ones. The worst was "What other treatments or
choices do people have if they do not take part?", which found nothing in two protocols. Test a question before relying on it.

**A stricter question to the decision model halves the extra passages.** Asked whether a passage "helps answer" the question, Gemini at
0.5 found 97% of the needed passages with 8.0 related and 1.6 irrelevant ones per question. Asked whether a complete answer "needs" the
passage, it found 95% with 4.4 and 0.5. With Gemini Flash-Lite judging the unsure ones it was 97% with 6.5 and 0.8. The strict question is
the default, because people using the app found the looser picks cluttered. Its weak spot is Risks in NCT05035082, which has no risk section: one of four
needed passages was evidence, two with the LLM, and the rest stayed in the unsure list.

**A question can be right and still ask for the wrong thing.** "What other treatments are available to participants besides the one being
studied?" picked the study's own control group. "What alternatives to taking part in this study does the document describe?" picks nothing
in the three protocols, none of which describes an alternative, and gives 0.97 or more to a sentence that does when one is put in.
`data/tests` has both questions, and `needed` may be empty there: then only extra picks count.

## Which method?

Which way of combining agent search, contents-first reading and passage scoring works best?

## Round two: a real decision model

Five public documents (three clinical protocols, two arXiv papers), four topics each, averages per question. On average 4.8
passages are needed. **Related** passages are on topic but not needed. Thresholds of 0.5 are plain defaults; 0.4 for Haiku
comes from round one.

| Option | Needed found | Related | Irrelevant | Needed found, share | Same picks when run again |
|---|---|---|---|---|---|
| Agent alone (contents, search, read) | 4.2 of 4.8 | 3.2 | 0.0 | 91% | 74% |
| Strands per sub-section, 0.5 | 4.1 of 4.8 | 8.2 | 7.2 | 81% | not repeated |
| Strands per sub-section, 0.5 + agent | 4.8 of 4.8 | 9.3 | 7.3 | 100% | 95% |
| Haiku rating, 0.4, mean of 3 runs | 4.8 of 4.8 | 7.5 | 0.7 | 99% | not measured |
| Haiku yes/no, 0.4, mean of 3 runs | 4.7 of 4.8 | 7.6 | 0.6 | 98% | 82% |
| Gemini Decision 2, whole document, 0.5 | 4.6 of 4.8 | 7.6 | 1.6 | 95% | 100% |
| **Gemini Decision 2, whole document, 0.5 + agent** | 4.8 of 4.8 | 8.3 | 1.6 | 99% | 91% |

All numbers: `results/round2.txt` and `results/thresholds.txt`. "+ agent" joins the picks of one agent run; its "same picks"
varies only through the agent. Every percentage of "needed found" also accepts an exact copy of a needed passage.

What we learned:

1. **Gemini Decision 2 behaves like Haiku, not like Strands.** Same passages, same yes/no question, same groups: the chance that a
   needed passage scores above an irrelevant one is 99 to 100% for Gemini on every document, 100% for Haiku (three documents) and
   77 to 88% for Strands. So the gap in round one came from the small Strands model, not from decision models as such.
2. **It repeats itself.** 4,568 answers asked again gave the same number to four decimals. The repeats came minutes to about an hour
   later, so a cache at Google's side cannot be excluded. The longest document was not repeated.
3. **It is sensitive to what else is in the request.** Between layouts (whole document, group, sub-section, single passage) the picks
   overlap 55 to 84%, and between two wordings of the question 69 to 83%. Fix the layout and the wording, and save both with the result.
4. **More context means fewer irrelevant picks** (0.5, "helps"): 1.6 with the whole document, 2.6 with groups, 2.8 with sub-sections,
   3.2 with single passages.
5. **Thresholds carry over imperfectly.** Chosen on four documents and used on the fifth, Gemini found 95% on average but 77% on the
   longest protocol. With the agent it was 98%, and 93% at worst. So keep an "unsure" band: of the 4.8 needed passages, 4.6 score
   at least 0.5, 0.1 lie between 0.1 and 0.5, and 0.05 lie below 0.1.
6. **Strands is best one passage at a time.** Neighbours in the same request confuse it (ranking 95 to 98% alone, 77 to 88% in groups).
   Strands plus agent finds everything needed but adds 7 irrelevant passages per question.
7. **Haiku in small groups is as good as in one reading** (three documents, two runs: 99% found against 98% at 0.5; same picks 83% against 78%).
8. **Valid keys.** All 15,136 keys that Haiku returned were valid. One Haiku run returned valid JSON with every value zero; it was
   repeated once and the failed file is in `results/round2/failed`. `keys.check_scores` now catches this.

How it was done, and its limits:

- Claude wrote the labels before any model ran on the documents; no person has reviewed them. Five documents, four topics.
- The longest protocol is over the free tier's 50,000 tokens a minute, so Gemini read it whole once per topic and for half of the passages
  at a time. On another document, asking per topic instead of all at once moved answers by 0.01 on average, 0.24 at most.
- The agent and the Haiku runs were Haiku helpers inside Claude Code, not the API. No medRxiv paper: the site refused the download.
- Microsoft's decision model is untested. OpenAI's needs another question than Gemini's (`results/consent/choosing-models.md`). A public benchmark puts Strands at 42% and hosted Jev at 64%
  ([2610.28522](https://arxiv.org/pdf/2610.28522)), which fits what we saw, but it does not cover them or Gemini.
- Google marks free-tier content as used to improve its products, paid content as not ([pricing](https://aistudio.google.com/docs/pricing)).
  Send only public documents through the free tier.

## Second opinion on the unsure passages

Gemini's evidence (0.5 or more) is kept; another model judges only the passages from 0.1 to 0.5, about 8 per question, shown inside their
section. Haiku and Sonnet each ran five times per document.

| Added to Gemini's evidence | Needed | Related | Irrelevant | Share found | Same picks | Two runs agree on a single passage |
|---|---|---|---|---|---|---|
| nothing | 4.6 of 4.8 | 7.6 | 1.6 | 95% | 100% | |
| every unsure passage | 4.8 of 4.8 | 11.8 | 5.5 | 99% | 100% | |
| unsure ones the Haiku agent had picked | 4.8 of 4.8 | 8.3 | 1.6 | 99% | 93% | 93% |
| unsure ones Haiku says yes to | 4.8 of 4.8 | 10.0 | 2.4 | 99% | 93% | 85% |
| **unsure ones Sonnet says yes to** | 4.8 of 4.8 | 9.0 | 2.0 | 99% | 96% | 95% |

Only 3 of the unsure passages are needed ones, all for one question of one document, so this test shows how well a second opinion
filters, not how reliably it rescues. A majority of three runs gives 98% same picks for both models, but those trios share runs.
Numbers: `results/second_opinion.txt`; run `python3 experiments/second_opinion.py`. Prompts and answers: `results/second`.

## Search only: Haiku writes the terms, code does the rest

Same five documents and labels. Haiku wrote 8 to 12 terms per question, five separate times, from the question alone or from the question
and the table of contents. Code searched every section (`src/docretrieval/search.py`), and no model judged relevance.

| Option | Needed found | Related | Irrelevant | Share found | Same picks |
|---|---|---|---|---|---|
| Terms from the question only, every match | 3.5 of 4.8 | 8.3 | 8.9 | 65% | 79% |
| Terms from question and contents, every match | 4.4 of 4.8 | 11.2 | 14.7 | 89% | 77% |
| Same, only the 15 best by rare terms and headings | 3.3 of 4.8 | 5.6 | 4.0 | 70% | 66% |
| Same, term by term until 25 are found | 3.7 of 4.8 | 8.4 | 9.3 | 79% | 76% |
| Five lists merged, every match | 4.7 of 4.8 | 13.1 | 23.1 | 95% | one list only |
| Five lists merged, Gemini decides (0.5) | 4.5 of 4.8 | 6.8 | 1.1 | 91% | one list only |

Two runs shared half of their terms. Following references to other sections found almost nothing extra (1 to 2 points). What search misses
are passages that answer without the expected words. A loop in which a model reads the hits and writes new terms was not tested here.
Numbers: `results/search_only.txt`; run `python3 experiments/search_only.py`. Terms and prompts: `results/terms`.

## Round one: two protocols

Averages over 2 clinical protocols, 4 topics (purpose, procedures, alternatives, risks) and 5 fresh runs per method.

| Method | Found | Right | Same picks | Found every time | Passages picked |
|---|---|---|---|---|---|
| Contents only | 0.63 | 0.85 | 0.80 | 0.57 | 13 |
| Agent: contents, search, read | 0.86 | 0.99 | 0.68 | 0.75 | 8 |
| Haiku reads the whole document | 0.88 | 0.97 | 0.72 | 0.83 | 10 |
| Low threshold, then a Haiku veto | 0.88 | 0.96 | 0.67 | 0.82 | 12 |
| Strands alone, 0.6 | 0.70 | 0.81 | 1.00 | 0.70 | 15 |
| Strands 0.6 + agent | 0.97 | 0.84 | 0.90 | 0.95 | 18 |
| Haiku scores every passage, 40 of 100 | 0.97 | 0.91 | 0.68 | 0.90 | 17 |
| Same, two scorings averaged, 30 of 100 | 1.00 | 0.89 | 0.76 | 1.00 | 21 |

- **Found**: share of the required passages that a run picked. **Right**: share of picks labelled required or related.
- **Same picks**: passages two runs share, divided by passages either picked. For averaged scorings, only pairs that share no run.
- **Found every time**: share of the required passages found in every run. For averaged scorings the ten pairs reuse the same
  five runs, so this number is flattering.

### What we learned

1. **Scoring every passage beats picking.** Asked to pick, Haiku leaves out needed passages. Asked to score them all, it
   ranks nearly all of them high. In NCT04973696 the clearest statement of the study's purpose sits in the statistics
   section: contents-only and veto runs missed it every time, and most agent and whole-document runs did too.
2. **A veto by a fresh Haiku call hurts.** It cut Found from 0.99 to 0.88 and made picks no more repeatable.
3. **A fixed model repeats itself but misses passages; the agent varies but fills the gaps.** Together they find 0.97.
   The price is more loosely related passages.
4. **Broad question or specific checks?** On the one protocol tested, taking the highest of four specific Strands checks
   found more at the same threshold but let in far more wrong passages (Right 0.46 against 0.92 at 0.6).
5. **Thresholds.** For Haiku scores, choosing the threshold on either protocol gave 40, which found 0.97 to 0.98 on the other.
   For Strands the choice did not carry over: with the agent it was 0.8 from one protocol and 0.6 from the other.

### Design proposed after round one

1. Cut the parsed document into numbered passages that never cross a section border.
2. Score every passage for the question twice and average. Keep everything above a low threshold.
3. Let an agent start from the contents, search and read, with hard limits. It may add passages, never drop one.
   In this test the agent added almost nothing on top of low-threshold Haiku scores, so this is a safety net to test further.
4. Do not let a model delete passages. Rank them, or mark them "required" and "related", and keep the reason.
5. Save the result per document and question, so that asking again returns the same passages.

Not tested yet: a saved plan of checks across wordings, growing the plan from found passages, step 4's marking, and
questions beyond the four topics.

### Limits of round one

- Two protocols and four topics. Differences of a few hundredths mean nothing.
- Claude wrote the labels before any model ran; no person has reviewed them. Some are debatable.
- "Right" counts related passages as right, which favours methods that pick many.
- The rule that a copy of a required passage also counts was added after the first results. It moves Found by at most 0.02.
- The agent's reading limit was raised from 60,000 to 120,000 characters after the first five runs on the long protocol ran
  into it. Those runs are in `results/runs/agent_small_budget`.
- Haiku ran as helper agents inside Claude Code, not through the API. It scored all passages in one reading.

## Is it new?

From a brief search, not a full review. The parts exist: a decision model walking a document tree
([2610.35868](https://arxiv.org/pdf/2610.35868)), questions split into logged yes/no checks
([2611.03179](https://arxiv.org/html/2611.03179)), and agentic keyword search ([2602.23368](https://arxiv.org/pdf/2602.23368)).
I found no paper that joins exhaustive scoring, an agent that may only add, and recorded verdicts, and measures how repeatable
the result is within one document. Agentic retrieval is known to vary: one study hit in 69.4% of cases in any of ten runs but
50.9% in all ten ([2611.31266](https://arxiv.org/pdf/2611.31266)).

Bolder ideas to try: estimate how many passages were missed by comparing independent runs (weak on small sets,
[2404.01176](https://arxiv.org/pdf/2404.01176)); check a random sample of rejected passages; remove the found passages and ask
whether anything is still missing.

## Run it

    python3 experiments/evaluate.py      # basic methods
    python3 experiments/combine.py       # combinations and thresholds
    python3 experiments/evaluate2.py     # round two
    python3 experiments/thresholds.py    # round two: thresholds on unseen documents, unsure band
    python3 -m pytest tests

They need only Python and the saved runs. `experiments/prompts.md` holds the exact instructions given to Haiku.
`experiments/score_strands.py` needs `strands-decider` and about 14 GB of memory; it resumes where it stopped.
`experiments/score_gemini.py` needs `GEMINI_API_KEY`, or a proxy that adds the key; it waits to stay within the free tier.
Agent limits are in `src/docretrieval/tools.py`: 40 calls, 120,000 characters read, and no repeated calls.

| Folder | Content |
|---|---|
| `data` | five parsed public documents (ClinicalTrials.gov, arXiv), labels, question plans |
| `data/consent-forms` | three public studies that posted both a protocol (parsed) and the consent form they really used (text), to compare drafts with. `test-set.json` lists ten more, picked by chance with `experiments/pick_protocols.py`: five to develop with, five to leave untouched until the end |
| `results/runs` | every Haiku output and the agent's call logs |
| `results/scores` | Strands scores of round one |
| `results/round2` | Haiku, Strands and Gemini outputs of round two |
| `results/*.txt` | printed output of the scripts |
