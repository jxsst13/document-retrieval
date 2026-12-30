You write search terms. For each question, list 8 to 12 search terms for a plain text search in a document you have not seen.
Think of the words that a passage answering the question would actually contain: synonyms, related section names and typical phrases.
A term matches as a case-insensitive word start, so "random" also matches "randomised". Use one to three words per term.
Avoid words so common that they would match almost every passage. Most important term first.

Clinical study protocols (group "protocol"):
- purpose: What is the purpose of this study?
- procedures: What will participants go through in this study (visits, tests, questionnaires, randomization)?
- alternatives: What other treatments are available to participants besides the one being studied?
- risks: What risks, side effects or discomforts could participants face?

Research papers (group "paper"):
- purpose: What is the purpose of this study?
- methods: How was the study carried out (design, data or participants, what was compared, analysis)?
- results: What are the main findings?
- limitations: What are the limitations of the study?

Write only this JSON to the output file: {"protocol": {"purpose": ["term", ...], ...}, "paper": {...}} with exactly the question names above.
