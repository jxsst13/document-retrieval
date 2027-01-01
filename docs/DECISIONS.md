# Decisions

Each entry gives the choice, what was rejected, the evidence, and the weak point. Entries marked **Judgement** rest on reasoning and not on a
measurement. The measurements are in [Experiments](EXPERIMENTS.md). When a decision changes, mark the old entry as replaced and add a new one, so that the reasons stay readable.

| Finding passages | Drafting consent forms |
|---|---|
| [1. Rate every passage instead of vector search](#1-rate-every-passage-instead-of-vector-search) | [10. Same repository, separate module](#10-same-repository-separate-module) |
| [2. A decision model first, an LLM for the unsure ones](#2-a-decision-model-first-an-llm-for-the-unsure-ones) | [11. Rules and templates are data](#11-rules-and-templates-are-data) |
| [3. A fixed number of steps, no agent](#3-a-fixed-number-of-steps-no-agent) | [12. Code puts in the template's wording](#12-code-puts-in-the-templates-wording) |
| [4. An "unsure" band instead of one threshold](#4-an-unsure-band-instead-of-one-threshold) | [13. A separate checker, code first](#13-a-separate-checker-code-first) |
| [5. A strict question to the decision model](#5-a-strict-question-to-the-decision-model) | [14. At most two revisions, and only of what is wrong](#14-at-most-two-revisions-and-only-of-what-is-wrong) |
| [6. One question per request, in the person's words](#6-one-question-per-request-in-the-persons-words) | [15. Notes are "must fix" or "nice to have"](#15-notes-are-must-fix-or-nice-to-have) |
| [7. Requests of 30,000 tokens](#7-requests-of-30000-tokens) | [16. No package inserts](#16-no-package-inserts) |
| [8. Models return keys, and replies are saved](#8-models-return-keys-and-replies-are-saved) | [17. A small model writes, a stronger one checks](#17-a-small-model-writes-a-stronger-one-checks) |
| [9. Every model can be swapped](#9-every-model-can-be-swapped) | [18. Half of the test studies stay untouched](#18-half-of-the-test-studies-stay-untouched) |
| | [19. Consent form code in its own folder](#19-consent-form-code-in-its-own-folder) |

# Finding passages

## 1. Rate every passage instead of vector search

- **Choice:** a model judges every passage of the document for every question.
- **Rejected:** vector search was ruled out at the start and not measured. Choosing from the contents list alone found 63% of the required passages. Word search with terms from an LLM
  found 65 to 89%, and five lists of terms together 95%, but with 23 irrelevant passages per question.
- **Evidence:** in NCT04973696 the clearest statement of the study's purpose sits in the statistics section. Methods that pick by heading missed it every time.
  See [round one](EXPERIMENTS.md#1-round-one-two-protocols) and [search only](EXPERIMENTS.md#4-search-only-an-llm-writes-the-terms-code-does-the-rest).
- **Weak point:** the whole document is read for every question. That suits one document, not a collection.

## 2. A decision model first, an LLM for the unsure ones

- **Choice:** the decision model rates every passage. An LLM judges only those in between, about 8 per question in the test.
- **Rejected:** an agent alone, which found 91% and made the same picks only 74% of the time. The decision model with an agent found 99%, but adding the LLM did as well
  with picks that were more alike from run to run (96% against 93%). Letting an LLM veto the picks of another model cut the share found from 99% to 88% in round one.
- **Evidence:** [round two](EXPERIMENTS.md#2-round-two-a-real-decision-model) and [second opinion](EXPERIMENTS.md#3-second-opinion-on-the-unsure-passages).
- **Weak point:** only 3 of the unsure passages in that test were needed ones, so it shows how well the LLM filters, not how reliably it rescues.

This replaced the design proposed after round one, in which an agent was to add passages.

## 3. A fixed number of steps, no agent

- **Choice:** plain Python runs the steps in order. Retries, splits and revisions are limited.
- **Rejected:** an agent loop or an agent framework. Results vary from run to run, and a loop needs limits of its own.
- **Evidence:** the agent's picks were the least repeatable part of round two.
- **Weak point:** the finder does not follow a reference to another section or search again with what it learned. In the search test, following references added only 1 to 2 points.

## 4. An "unsure" band instead of one threshold

- **Choice:** 0.5 and above is evidence, below 0.1 is rejected, and the LLM judges the rest. What it turns down stays visible as unsure.
- **Rejected:** one threshold. Chosen on four documents and used on the fifth, it found 95% on average but 77% on the longest protocol.
- **Evidence:** of 4.8 needed passages per question, 4.6 score at least 0.5, 0.1 lie in the band, and 0.05 lie below 0.1.
- **Weak point:** the values suit Gemini. Another model needs its own, as Luna does (0.9 and 0.1).

## 5. A strict question to the decision model

- **Choice:** "Does passage [57] state a fact that a complete answer to this question needs".
- **Rejected:** "helps answer", which found 97% but with 8.0 related and 1.6 irrelevant passages per question. The strict question found 95% with 4.4 and 0.5.
  People using the app found the looser picks cluttered.
- **Evidence:** [window and wording](EXPERIMENTS.md#5-size-of-the-window-and-wording-of-the-question).
- **Weak point:** risks in NCT05035082, which has no section on risks: one of four needed passages was evidence, two with the LLM. So the consent form's
  section on risks also reads the unsure passages.

## 6. One question per request, in the person's words

- **Choice:** each question is sent on its own and word for word.
- **Rejected:** rewriting the question. Longer rewordings found 76% where plain questions found 94%. Also rejected: several questions in one request, which
  found the same with less than half the tokens, but then a result depends on what else is asked.
- **Weak point:** more tokens, and a badly worded question stays one. "What other treatments or choices do people have if they do not take part?" found nothing in two protocols.

## 7. Requests of 30,000 tokens

- **Choice:** by default, a longer document is sent in parts of at most 30,000 tokens.
- **Rejected:** the whole document at once, which only some models can read.
- **Evidence:** at that size Gemini found 97% of the needed passages, with the whole document 95%. Irrelevant picks were the same.
- **Weak point:** four of the five test documents fit in one or two parts. A much longer protocol may behave differently.

## 8. Models return keys, and replies are saved

- **Choice:** models answer with passage or sentence numbers, and code looks up headings, pages and quotes. Every reply is saved under a hash of the whole request.
- **Rejected:** letting a model copy quotes, which would need checking word by word (**Judgement**).
- **Evidence:** all 15,136 keys that Haiku returned were valid. One run returned valid JSON with every value zero, which the check now catches.
- **Weak point:** a real key can still be the wrong one. That is what the checker and the person are for.

## 9. Every model can be swapped

- **Choice:** models, sizes, thresholds and prices are blocks in `settings.toml`, behind one interface for decision models and one for LLMs.
- **Rejected:** building on one provider. Models change quickly, and not everyone has access to the same ones.
- **Weak point:** a new model is not plug and play. With Gemini's question, Luna found 46% of the needed passages. With its own question and thresholds, and with Luna
  also judging the unsure ones, it found 99%.

# Drafting consent forms

## 10. Same repository, separate module

- **Choice:** the drafting module uses the finder, and the finder does not know about it.
- **Rejected:** a repository of its own, which would need a published interface between two parts that still change together (**Judgement**).
- **Weak point:** the web app and its page held both. Since [19](#19-consent-form-code-in-its-own-folder) they are mostly apart.

## 11. Rules and templates are data

- **Choice:** common rules, consent form rules and one template are three TOML files. One page lists all rules by step, and a test keeps it up to date.
- **Rejected:** rules inside prompts in the code, which a person who writes consent forms could not read or change.
- **Weak point:** only one template and one kind of document exist, so it is not proven that a second one needs no code.

## 12. Code puts in the template's wording

- **Choice:** NIH's own text is never written by a model. Where NIH offers several texts, a model suggests one and a person confirms it. What the protocol does not say becomes a marked blank.
- **Rejected:** letting a model write the whole form, which could change required wording without anyone noticing, or fill a gap with a guess.
- **Weak point:** many blanks. About half are details that only the site knows. Some, such as the sponsor's name, could be read from the protocol but are not yet.

## 13. A separate checker, code first

- **Choice:** the checker gets only text, evidence and rules, and never rewrites. Code checks numbers, citations and wording, and an LLM judges the rest.
- **Rejected:** letting the writer judge its own text. Counting shared words to find repeats was replaced by the LLM's judgement: 10 pairs flagged by counting were mostly no repeats.
- **Evidence:** 28 to 30 of 31 planted mistakes caught and none clearly missed with GPT-6.1 Sol, see [planted mistakes](EXPERIMENTS.md#6-checking-drafts-planted-mistakes).
- **Weak point:** the same text gets different notes from one check to the next. All 8 notes from the number check in the fair test were false alarms.

## 14. At most two revisions, and only of what is wrong

- **Choice:** statements without a problem stay as they are. Of all rounds, the one with the fewest problems that must be fixed is kept, and of equals the latest.
- **Rejected:** revising until nothing is left, which may never end, and rewriting whole sections, which can break what was right (**Judgement**).
- **Weak point:** a later round can lose a fact. The third draft of NCT03990571 lost two that the second one had. Both have a note.

## 15. Notes are "must fix" or "nice to have"

- **Choice:** only "must fix" notes need an answer before approval. A note says what to do in at most 25 words.
- **Rejected:** one long list. First drafts had 15 serious notes per form, and single notes ran to 109 words, which is too much to work through.
- **Evidence:** third drafts have 6.2 per form, and 7.0 on new studies. With the sorting, all 28 planted mistakes that were caught were "must fix".
- **Weak point:** when unsure, the checker says "must fix", so some of these notes are small.

## 16. No package inserts

- **Choice:** the protocol is the only source. The form reminds the person to compare the risks with the package insert and names the treatments whose risks the protocol leaves out.
- **Rejected:** reading package inserts as a second source for risks. It was built and taken out again before any paid test, because comparing the risks is the researcher's job in the review.
- **Weak point:** risks stay the biggest gap between the drafts and the forms really used.

## 17. A small model writes, a stronger one checks

- **Choice:** for the test drafts, GPT-6 Luna finds and writes, and GPT-6.1 Sol checks.
- **Rejected:** Luna for everything, which was cheaper but missed more planted mistakes than Sol. Gemini Flash-Lite caught 22 of 31. GPT-6.2 Sol caught as many as 6.1 but made 24 complaints about correct text instead of 9.
- **Evidence:** [choosing the models](../results/consent/choosing-models.md). Claude Sonnet 5.6 caught all 31 on an earlier version of the text.
- **Weak point:** one run each, on protocols already used while building. `settings.toml` still starts with Gemini to find, and Claude Sonnet to write and check.

## 18. Half of the test studies stay untouched

- **Choice:** ten public studies were picked by chance. Rules were changed on five. The other five were drafted once, at the end, with the rules frozen.
- **Rejected:** measuring on the studies the rules were made on, which shows only that the rules fit those.
- **Evidence:** 7.0 "must fix" notes per form on the untouched half, 6.2 on the other.
- **Weak point:** the untouched half is used up. Another fair test needs new studies.

## 19. Consent form code in its own folder

- **Choice:** the project is called GroundedDraft, because it drafts documents and no longer only finds passages. What is only for consent forms is in `consent_form/`,
  so that a second app, for example for research papers, can sit beside it.
- **Rejected:** a repository for the engine and one for each app. A change that touches both would need two pull requests, and only a second app will show which
  drafting parts are truly shared. Also rejected for now: a general way to plug in apps (**Judgement**).
- **Weak point:** the page's buttons and the `templates/` folder still know only consent forms. See [a second app](ARCHITECTURE.md#a-second-app).
