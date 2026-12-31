# Choosing the models, 31 December 2026

One run each, on protocols already used while building.

## Finding passages (5 documents, 24 questions)

| Decision model, unsure passages judged by | Needed passages found | Irrelevant per question |
|---|---|---|
| Gemini Decision 2, Flash-Lite (4 of the documents' question sets, 20 questions, 30 December) | 97% | 0.8 |
| GPT-6 Luna, Gemini's strict question, Luna | 66% | 0.1 |
| GPT-6 Luna, "belongs in a complete answer", evidence from 0.5, nobody | 97% | 5.4 |
| GPT-6 Luna, "belongs in a complete answer", evidence from 0.9, Luna | 99% | 3.4 |

The question and the threshold for Luna were chosen on these same documents, so 99% is likely a little too good for new ones.
Luna rounds to two decimals, so a part of a document without anything relevant is zero throughout.

## Checking (31 planted mistakes, anakinra)

| Checker | Caught | Unclear | Missed | Complaints about the correct text |
|---|---|---|---|---|
| Claude Sonnet 5.6 (first version of the text) | 31 | 0 | 0 | 15 |
| GPT-6.1 Sol | 30 | 1 | 0 | 9 |
| GPT-6.2 Sol | 30 | 1 | 0 | 24 |
| GPT-6 Luna | 28 | 2 | 1 | 15 |
| Gemini Flash-Lite | 22 | 0 | 9 | 2 |

"Unclear": the same kind of complaint was already there without the mistake.

## A whole form (anakinra), Luna for everything

8 minutes, $0.13 for the LLM and about $0.07 for the decision model (720,000 tokens). Complete, but it chose "paid" although the
protocol pays only for travel, and wrote "The protocol does not say how often" into the patients' text. Sol, asked to check three of its
sections, also found that the rule on birth control for all participants was missing. A check by Sol costs about $0.03.

## Prompt caching at OpenAI

GPT-6 stores the beginning of every prompt by default, for 1.25 times the price of reading it, and reads it back for a tenth (Luna; Sol less) if a
later request begins exactly alike. Tried with small requests: another JSON schema or another system prompt already prevents that. Our writing
and checking requests differ in both from round to round, so nothing would be read back. `llms.py` therefore turns storing off for GPT-6.
The decision requests keep it: every question about a part of a document begins with the same text, and the second question read 94% of it back.

## Chosen

GPT-6 Luna finds the passages and writes, GPT-6.1 Sol checks: `uv run experiments/consent_set.py luna --checker sol --decision luna`.
