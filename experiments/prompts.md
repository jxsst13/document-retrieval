# What the Haiku helpers were told

Each helper starts fresh, handles one document (`D` = its folder) and all four topics, and writes one JSON file.
None of them can see the labels or another run's output.

## Shared part

> Only use the files and commands named here; do not open anything else under /tmp or /home. Do not start other agents.
> The document is a clinical study protocol, cut into numbered passages. For each of four questions, pick the passages
> that a complete answer needs. Leave out passages that only repeat the topic's words or are only loosely related.
>
> - purpose: What is the purpose of this study?
> - procedures: What will participants go through in this study (visits, tests, questionnaires, randomization)?
> - alternatives: What other treatments are available to participants besides the one being studied?
> - risks: What risks, side effects or discomforts could participants face?
>
> Write only this JSON to OUT: {"purpose": [numbers], "procedures": [...], "alternatives": [...], "risks": [...]}
> Then reply with just "done".

## toc
> Read D/toc.txt, the contents list with the passage numbers of each heading. Choose from the headings alone. Do not read the passages.

## agent
> Work like a coding agent exploring a codebase. Commands (at most 40 calls):
> `python3 /tmp/helpers/tool/t.py D RUN toc`, `... search "word|other word"`, `... read 12 13 14`.
> Start from the contents, search for words and related words, read what looks promising, follow references to other
> sections, and search again with what you learned. Only pick passages you have read. Stop when a round finds nothing new.

## whole
> Read all of D/document_*.txt from start to end, then choose.

## score
> Read all of D/document_*.txt. Give every passage a score from 0 to 100 for each question: how much a complete answer
> needs it. Judge each passage on its own, by reading it, not with a keyword script. OUT is
> {"purpose": {"0": score, ...}, "procedures": {...}, "alternatives": {...}, "risks": {...}}. Leave out scores below 10.

## judge
> CANDIDATES holds, per question, passages that other tools suggested. Some are wrong. Read each one in full and keep only
> those a complete answer needs.
