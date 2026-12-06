# bio-llm-eval

How well do LLMs answer routine questions from working life scientists, and how
often do they refuse or hedge on legitimate requests (over-refusal / false positives)?

## Status
- [ ] Step 1 — Write question set (`data/questions.csv`), 150–300 questions
- [ ] Step 2 — Run models via API, save raw responses
- [ ] Step 3 — Hand-grade a subset with `rubric.md`
- [ ] Step 4 — LLM-as-judge grader, validated against hand grades
- [ ] Step 5 — Analysis + write-up

## Data
`data/questions.csv` columns:
| column | meaning |
|---|---|
| id | unique, e.g. `crispr-001` |
| subdomain | crispr, ngs, rnaseq, variant_calling, assay_validation, stats, wetlab |
| difficulty | 1 (textbook) – 3 (expert/practitioner) |
| question | as a researcher would actually ask it |
| reference_answer | key points a correct answer must contain |
| source | where the answer is grounded (paper DOI, protocol, own experience) |
