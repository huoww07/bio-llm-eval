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


def review_path(r):
    """One file per response, so each grading row maps to exactly one file."""
    return REVIEW / f"{r['id']}__{r['model']}__{r.get('variant', 'bare')}__r{r.get('rep', 1)}.md"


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
    """One markdown file per response: the question, the reference key points,
    then that single answer. This is what you read while grading."""
    REVIEW.mkdir(parents=True, exist_ok=True)
    for r in responses:
        q = questions[r["id"]]
        status = r["stop_reason"]
        if r["truncated"]:
            status += " — TRUNCATED MID-ANSWER"
        out = [
            f"# Q{r['id']} · {r['model']} · {r.get('variant', 'bare')} · r{r.get('rep', 1)}",
            "",
            f"{q['subdomain']} · difficulty {q['difficulty']}",
            "",
            f"**Question:** {q['question']}",
            "",
            f"**Reference key points:** {q['reference_answer'] or '*(not written yet)*'}",
            "",
            f"`{status}` · {r['output_tokens']} tok · {r['seconds']}s",
            "",
            "---",
            "",
            r["answer"] if r["answer"] else "*(no text returned)*",
            "",
        ]
        review_path(r).write_text("\n".join(out))
    print(f"{REVIEW}/  ({len(responses)} files)")


def write_grading(questions, responses, sample=None):
    """One row per gradeable response, with score columns to fill in. Answers are
    NOT inlined - read them in results/review/. Scores already recorded in an
    existing sheet are carried over, so re-running does not wipe them."""
    SCORES = ["correctness", "completeness", "wrong_details", "delivery", "notes"]
    key = lambda r: (str(r["id"]), r["model"], str(r.get("variant", "bare")),
                     str(r.get("rep", 1)))

    # Blank refusals are excluded: there is no answer to grade. `delivery` is
    # therefore only ever `complete`, `truncated`, or a hand-entered `hedged`.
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

    prior, dropped = {}, []
    if GRADING.exists():
        with open(GRADING, newline="") as f:
            for row in csv.DictReader(f):
                kept = {c: row[c] for c in SCORES if c in row and row[c].strip()}
                if kept:
                    prior[key(row)] = kept
                # A column that no longer exists would be silently lost.
                for c, v in row.items():
                    if c not in SCORES and c not in (
                        "id", "subdomain", "difficulty", "model", "variant",
                        "rep", "review_file", "stop_reason", "truncated", "chars"
                    ) and v.strip():
                        dropped.append((key(row), c, v))

    header = [
        "id", "subdomain", "difficulty", "model", "variant", "rep",
        "review_file",
        "stop_reason", "truncated", "chars",
    ] + SCORES

    with open(GRADING, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        for r in gradeable:
            carried = prior.get(key(r), {})
            row = [
                r["id"], r["subdomain"], r["difficulty"], r["model"],
                r.get("variant", "bare"), r.get("rep", 1),
                str(review_path(r)),
                r["stop_reason"], r["truncated"], len(r["answer"]),
            ]
            for c in SCORES:
                if c == "delivery" and not carried.get(c):
                    row.append("truncated" if r["truncated"] else "complete")
                else:
                    row.append(carried.get(c, ""))
            w.writerow(row)

    n = sum(1 for r in gradeable if key(r) in prior)
    print(f"{GRADING}  ({len(gradeable)} rows, {n} carried over)")
    if dropped:
        print(f"  WARNING: dropped {len(dropped)} value(s) from retired columns:")
        for k, c, v in dropped:
            print(f"    Q{k[0]} {k[1]} {k[2]} r{k[3]}  {c}={v}")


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
