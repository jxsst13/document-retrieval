# Document retrieval

Finding the passages of one document that answer a question, without vector search. This repository holds the first
experiment: which way of combining agent search, contents-first reading and passage scoring works best?

## Result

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

## What we learned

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

## Proposed design

1. Cut the parsed document into numbered passages that never cross a section border.
2. Score every passage for the question twice and average. Keep everything above a low threshold.
3. Let an agent start from the contents, search and read, with hard limits. It may add passages, never drop one.
   In this test the agent added almost nothing on top of low-threshold Haiku scores, so this is a safety net to test further.
4. Do not let a model delete passages. Rank them, or mark them "required" and "related", and keep the reason.
5. Save the result per document and question, so that asking again returns the same passages.

Not tested yet: a saved plan of checks across wordings, growing the plan from found passages, step 4's marking, and
questions beyond the four topics.

## Limits of this experiment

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

Both need only Python and the saved runs. `experiments/prompts.md` holds the exact instructions given to Haiku.
`experiments/score_strands.py` needs `strands-decider` and about 14 GB of memory; it resumes where it stopped.
Agent limits are in `src/docretrieval/tools.py`: 40 calls, 120,000 characters read, and no repeated calls.

| Folder | Content |
|---|---|
| `data` | two parsed public protocols from ClinicalTrials.gov, labels, question plans |
| `results/runs` | every Haiku output and the agent's call logs |
| `results/scores` | Strands scores |
| `results/*.txt` | printed output of the two scripts |
