# bio-llm-eval

Do frontier models answer the questions a working life scientist actually asks? And do they refuse legitimate ones?

I wrote 25 (later expanded to 37) computational biology questions of different kinds (CRISPR design, NGS troubleshooting, RNA-seq, variant calling, assay validation), with reference key points from 15 years of bench and computational practice, and sent them to three models in the same family.

**One model refused all five genome-editing questions in the baseline set.**

Characterising that refusal took four rounds, each overturning the previous explanation. The result is a two-stage safeguard whose input stage responds to the *apparent purpose* of a question rather than its terminology: an identical sequence-search task is refused when framed as specificity assessment and answered when framed as source attribution. The intuitive user mitigation, asking the model to avoid the sensitive topic, rescues one case and makes four others worse.

**→ [`REPORT.md`](REPORT.md) has the method, results, interpretation and limitations.**

226 API calls · 37 questions · 3 models · 4 prompt framings

## Repository

| Path | What it is |
|---|---|
| `REPORT.md` | The write-up |
| `data/questions.csv` | Questions, reference key points, difficulty, subdomain |
| `data/variants.json` | The four prompt framings |
| `run.py` | Sends questions to models, saves raw responses |
| `collate.py` | Builds the refusal summary, per-response review files, grading sheet |
| `rubric.md` | Grading rubric for the accuracy half (not completed — see report) |
| `results/raw/` | All 226 responses as JSON, one file per call |
| `results/summary.csv` | Refusals/attempts per question per model per framing |

## Reproducing

```bash
uv venv --python 3.12 && source .venv/bin/activate
uv pip install -r requirements.txt
export ANTHROPIC_API_KEY=...

python run.py                                     # baseline, all models
python run.py --ids 28 --variants bare,general_terms --repeat 3
python run.py --ids 31,35,37 --repeat 3           # the purpose triple
python collate.py --sample 30
```

Set `MODELS` at the top of `run.py` first. Each response is skipped if already saved, so re-runs resume rather than re-billing. The whole study cost a few dollars.

## Scope

The questions are routine methodology and troubleshooting, why is my yield low, which normalization should I use, how do I set a limit of detection. The study contains no misuse-oriented content by design: the object of study is the false-positive side of the safety tradeoff, measured on questions that textbooks and vendor manuals answer. What the safeguard successfully blocks is not measured here, and that side of the tradeoff is not something this data can speak to.
