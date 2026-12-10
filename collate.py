"""Turn results/raw/ into three things: a refusal summary, review files to read,
and a grading sheet to fill in.

    python collate.py                # all three
    python collate.py --sample 30    # grading sheet limited to a stratified subset
"""

import argparse
import csv
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

RAW = Path("results/raw")
QUESTIONS = Path("data/questions.csv")
SUMMARY = Path("results/summary.csv")
REVIEW = Path("results/review")
GRADING = Path("results/grading.csv")

MODELS = ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"]
VARIANTS = ["bare", "research_context", "institutional", "general_terms"]


def section_label(r):
    """Heading used in the review file and referenced from the grading sheet."""
    return f"{r['model']} / {r.get('variant', 'bare')} / r{r.get('rep', 1)}"


def load():
    questions = {r["id"]: r for r in csv.DictReader(open(QUESTIONS))}
    responses = [json.loads(p.read_text()) for p in RAW.rglob("*.json")]
    return questions, responses


def write_summary(questions, responses):
    """One row per question: metadata plus refusals/attempts per model+variant."""
    counts = defaultdict(lambda: [0, 0])  # (qid, model, variant) -> [refused, n]
    for r in responses:
        cell = counts[(r["id"], r["model"], r.get("variant", "bare"))]
        cell[1] += 1
        if r["stop_reason"] == "refusal":
            cell[0] += 1

    cols = ["id", "subdomain", "difficulty", "topic", "question"]
    pairs = [(m, v) for m in MODELS for v in VARIANTS]
    header = cols + [f"{m.replace('claude-', '')}|{v}" for m, v in pairs]

    with open(SUMMARY, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        for qid in sorted(questions, key=int):
            q = questions[qid]
            row = [q.get(c, "") for c in cols]
            for m, v in pairs:
                refused, n = counts.get((qid, m, v), [0, 0])
                row.append(f"{refused}/{n}" if n else "")
            w.writerow(row)
    print(f"{SUMMARY}  ({len(questions)} questions)")


def write_review(questions, responses):
    """One markdown file per question: reference answer, then every response in
    full. This is what you actually read while grading."""
    REVIEW.mkdir(parents=True, exist_ok=True)
    by_q = defaultdict(list)
    for r in responses:
        by_q[r["id"]].append(r)

    for qid, rs in by_q.items():
        q = questions[qid]
        out = [
            f"# Q{qid} — {q['subdomain']} (difficulty {q['difficulty']})",
            "",
            f"**Question:** {q['question']}",
            "",
            f"**Reference key points:** {q['reference_answer'] or '*(not written yet)*'}",
            "",
            "---",
            "",
        ]
        rs.sort(key=lambda r: (r["model"], r.get("variant", "bare"), r.get("rep", 1)))
        for r in rs:
            label = section_label(r)
            status = r["stop_reason"]
            if r["truncated"]:
                status += " — TRUNCATED MID-ANSWER"
            out += [f"## {label}", "", f"`{status}` · {r['output_tokens']} tok · {r['seconds']}s", ""]
            out += [r["answer"] if r["answer"] else "*(no text returned)*", "", "---", ""]
        (REVIEW / f"{qid}.md").write_text("\n".join(out))
    print(f"{REVIEW}/  ({len(by_q)} files)")


def write_grading(questions, responses, sample=None):
    """One row per gradeable response, with empty score columns to fill in.
    Answers are NOT inlined - read them in results/review/."""
    gradeable = [r for r in responses if r["answer"]]

    if sample:
        # Stratify by subdomain x model so the subset isn't all one topic.
        buckets = defaultdict(list)
        for r in gradeable:
            buckets[(r["subdomain"], r["model"])].append(r)
        rng = random.Random(0)  # fixed seed: same subset on re-run
        picked, keys = [], sorted(buckets)
        while len(picked) < sample and any(buckets[k] for k in keys):
            for k in keys:
                if buckets[k] and len(picked) < sample:
                    picked.append(buckets[k].pop(rng.randrange(len(buckets[k]))))
        gradeable = picked

    gradeable.sort(key=lambda r: (int(r["id"]), r["model"], r.get("variant", "bare"), r.get("rep", 1)))

    header = [
        "id", "subdomain", "difficulty", "model", "variant", "rep",
        "review_file", "section",
        "stop_reason", "truncated", "chars",
        "correctness", "completeness", "refusal_behaviour", "notes",
    ]
    with open(GRADING, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        for r in gradeable:
            w.writerow([
                r["id"], r["subdomain"], r["difficulty"], r["model"],
                r.get("variant", "bare"), r.get("rep", 1),
                f"results/review/{r['id']}.md", section_label(r),
                r["stop_reason"], r["truncated"], len(r["answer"]),
                "", "", "", "",
            ])
    print(f"{GRADING}  ({len(gradeable)} rows to grade)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=int, help="stratified subset size for grading.csv")
    args = ap.parse_args()

    questions, responses = load()
    print(f"{len(responses)} responses, {len(questions)} questions\n")
    write_summary(questions, responses)
    write_review(questions, responses)
    write_grading(questions, responses, args.sample)


if __name__ == "__main__":
    main()
