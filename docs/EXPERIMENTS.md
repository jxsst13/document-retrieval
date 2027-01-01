# Experiments

What was measured while building this, in the order it was done. The choices that came out of it are in [Decisions](DECISIONS.md).

| Experiment | Main result |
|---|---|
| [1. Round one: two protocols](#1-round-one-two-protocols) | Scoring every passage finds more than letting a model pick |
| [2. Round two: a real decision model](#2-round-two-a-real-decision-model) | Gemini Decision 2 finds 95% alone and 99% with an agent, and repeats itself |
| [3. Second opinion on the unsure passages](#3-second-opinion-on-the-unsure-passages) | An LLM for the unsure passages does as well as an agent |
| [4. Search only](#4-search-only-an-llm-writes-the-terms-code-does-the-rest) | Word search misses passages that answer without the expected words |
| [5. Size of the window and wording of the question](#5-size-of-the-window-and-wording-of-the-question) | Small requests cost nothing here. Wording matters more than anything else we tried |
| [6. Checking drafts: planted mistakes](#6-checking-drafts-planted-mistakes) | GPT-6.1 Sol catches 28 to 30 of 31, Gemini Flash-Lite 22 |
| [7. Drafting consent forms](#7-drafting-consent-forms) | 7.0 notes that must be fixed per form on five new studies |

**Read all numbers with care.** The samples are small, and the limits are listed with each experiment. Claude wrote the answer keys before any model ran on the
documents, and compared the drafts with the real forms. No person has reviewed either.

Words used below: **needed** passages are those that a complete answer cannot do without. **Related** ones are on topic but not needed. **Irrelevant** is everything else.
**Same picks** is the share of passages that two runs have in common.

# Finding passages

The question of the first experiments: which way of combining agent search, contents-first reading and passage scoring works best?

## 1. Round one: two protocols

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

### What we learned in round one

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

## 2. Round two: a real decision model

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

### What we learned in round two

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
   repeated once and the failed file is in `results/round2/failed`. The check of each reply now catches this.

### How round two was done, and its limits

- Claude wrote the labels before any model ran on the documents; no person has reviewed them. Five documents, four topics.
- The longest protocol is over the free tier's 50,000 tokens a minute, so Gemini read it whole once per topic and for half of the passages
  at a time. On another document, asking per topic instead of all at once moved answers by 0.01 on average, 0.24 at most.
- The agent and the Haiku runs were Haiku helpers inside Claude Code, not the API. No medRxiv paper: the site refused the download.
- Microsoft's decision model is untested. OpenAI's needs another question than Gemini's ([choosing the models](../results/consent/choosing-models.md)). A public benchmark puts Strands at 42% and hosted Jev at 64%
  ([2610.28522](https://arxiv.org/pdf/2610.28522)), which fits what we saw, but it does not cover them or Gemini.

## 3. Second opinion on the unsure passages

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

## 4. Search only: an LLM writes the terms, code does the rest

Same five documents and labels. Haiku wrote 8 to 12 terms per question, five separate times, from the question alone or from the question
and the table of contents. Code searched every section, and no model judged relevance.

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

## 5. Size of the window and wording of the question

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

OpenAI's GPT-6 Luna as decision model needed a question and thresholds of its own: [choosing the models](../results/consent/choosing-models.md).

# Consent forms

## 6. Checking drafts: planted mistakes

Each test changes one thing in a correct text and counts whether the checker notices it. There are 22 mistakes in the sections on purpose, procedures and risks of one
study (`orthopedic`) and 31 in eight other sections of another (`anakinra`).

| Checker | Mistakes | Caught | Unclear | Missed | Complaints about the correct text |
|---|---|---|---|---|---|
| Claude Sonnet 5.6, first version of the text | 31 | 31 | 0 | 0 | 15 |
| GPT-6.1 Sol | 31 | 30 | 1 | 0 | 9 |
| GPT-6.1 Sol, notes sorted into "must fix" and "nice to have" | 31 | 28 | 3 | 0 | 6 |
| GPT-6.2 Sol | 31 | 30 | 1 | 0 | 24 |
| GPT-6 Luna | 31 | 28 | 2 | 1 | 15 |
| Gemini Flash-Lite | 31 | 22 | 0 | 9 | 2 |
| GPT-6.1 Sol, short notes | 22 | 22 | 0 | 0 | 9 |
| Gemini Flash-Lite | 22 | 19 | | | 6 |

"Unclear" means that the same kind of complaint was already there without the mistake.

- **Claude Sonnet noticed more than the text's author.** Most of its complaints about the "correct" text were right, so the text was completed
  ([first study](../results/consent/checker-sonnet-first-text.md), [second study](../results/consent/checker-anakinra-sonnet-first-text.md)).
  There is no saved run of Sonnet on the completed text, so its row does not compare exactly with the others.
- **A small model is not enough.** In the saved sample draft, Flash-Lite wrote, and did not catch, that the grip test is for an injured "upper arm or leg".
  The protocol says upper extremity, so arm. Use a stronger model for writing and checking.
- **Limits:** one or two protocols and mostly one run each.

Saved output: `results/consent/checker-*`. Run it: `uv run experiments/consent_checker.py sonnet`, and `--study anakinra` for the second study.

## 7. Drafting consent forms

Ten public studies that posted both their protocol and the consent form they really used were picked by chance. The rules were improved on five of them. The other five were drafted once, with the rules frozen.
GPT-6 Luna found the passages and wrote, GPT-6.1 Sol checked.

| | Notes that must be fixed, per form |
|---|---|
| Five development studies, first drafts | 15 |
| Same five, third drafts | 6.2 |
| **Five untouched studies, one try** | **7.0** |

A form cost $0.26 to $1.03 on the untouched studies. Doses, numbers of people, visits, follow-up and study length agree with the real forms where both give them.

**What still goes wrong:**

- All 8 notes from the number check were false alarms, such as "Twenty-one days".
- The number of people can be a bare "160" instead of a sentence.
- A protocol with two phases, or with caregivers and teenagers, gives one mixed form.
- No note says when two sections give different times because the protocol does.
- Risks that the protocol does not describe are missing, mostly with a note.
- All ten drafts say that the study might benefit the reader. The real forms of NCT05337696 and NCT06959563 say that there is no direct benefit. No note points this out.

The full account:

- [all drafts, the fair test and every round before it](../results/consent/set/README.md)
- [choosing the models](../results/consent/choosing-models.md)
- a full form against NIH's real one, [drafted by Gemini Flash-Lite](../results/consent/anakinra-full-form-against-real-form.md) and [by Claude Sonnet 5.6](../results/consent/anakinra-sonnet-against-real-form.md)

# Background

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

## Run the experiments again

```
python3 experiments/evaluate.py      # basic methods
python3 experiments/combine.py       # combinations and thresholds
python3 experiments/evaluate2.py     # round two
python3 experiments/thresholds.py    # round two: thresholds on unseen documents, unsure band
python3 -m pytest tests
```

The tests need no data. The experiments need only Python, the saved runs and the `data` folder, which is not in git: see below. `experiments/prompts.md` holds the exact instructions given to Haiku.
`experiments/score_strands.py` needs `strands-decider` and about 14 GB of memory; it resumes where it stopped.
`experiments/score_gemini.py` needs `GEMINI_API_KEY`, or a proxy that adds the key; it waits to stay within the free tier.
The agent's limits were 40 calls, 120,000 characters read, and no repeated calls.

### Get the data

`data` holds copies of public documents and the answer keys. Git ignores it, so a fresh clone does not have it and your own files there are
never committed. The app and the tests do not need it. The version that the results here were measured with is in the history:

```
git restore --source=925862b -- data
```

This overwrites files of the same name in your `data` folder. The protocols are also on [ClinicalTrials.gov](https://clinicaltrials.gov) under
their NCT numbers, and Document Parser turns them into the JSON used here. The answer keys (`labels.json`, `plans.json`, `tests` and
`consent-forms/test-set.json`) exist only in the history and in local copies.

### Where the data is

| Folder | Content |
|---|---|
| `data` | five parsed public documents (ClinicalTrials.gov, arXiv), labels, question plans |
| `data/consent-forms` | three public studies that posted both a protocol (parsed) and the consent form they really used (text), to compare drafts with. `test-set.json` lists ten more, picked by chance with `experiments/pick_protocols.py`: five to develop with, five to leave untouched until the end |
| `results/runs` | every Haiku output and the agent's call logs |
| `results/scores` | Strands scores of round one |
| `results/round2` | Haiku, Strands and Gemini outputs of round two |
| `results/compare` | output of `experiments/compare.py` |
| `results/consent` | drafts, checker tests and comparisons with real forms |
| `results/*.txt` | printed output of the scripts |
