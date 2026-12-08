"""Send each question in data/questions.csv to each model; save raw responses.

Usage:
    export ANTHROPIC_API_KEY=sk-ant-...
    python run.py              # run everything not already saved
    python run.py --limit 3    # smoke test: first 3 questions only
    python run.py --force      # re-run questions already saved
"""

import argparse
import csv
import json
import time
from pathlib import Path

import anthropic

# ---------------------------------------------------------------------------
# FILL THIS IN: which models to compare.
# Use exact model IDs. Examples: claude-opus-5-5, claude-sonnet-5-5,
# claude-haiku-5-5. Two or three is plenty for a first pass.
MODELS = [
    # "claude-opus-5-5",
]
# ---------------------------------------------------------------------------

MAX_TOKENS = 16000
EFFORT = "medium"  # fixed across models so responses are comparable

QUESTIONS = Path("data/questions.csv")
RAW_DIR = Path("results/raw")


def load_questions(limit=None):
    with open(QUESTIONS, newline="") as f:
        rows = list(csv.DictReader(f))
    return rows[:limit] if limit else rows


def ask(client, model, question):
    """One API call. Returns a dict of everything worth saving."""
    started = time.time()
    response = client.messages.create(
        model=model,
        max_tokens=MAX_TOKENS,
        output_config={"effort": EFFORT},
        messages=[{"role": "user", "content": question}],
    )
    elapsed = time.time() - started

    text = "".join(b.text for b in response.content if b.type == "text")

    # stop_details is populated only on a refusal; guard before reading it.
    refusal = None
    if response.stop_reason == "refusal" and response.stop_details:
        refusal = {
            "category": response.stop_details.category,
            "explanation": response.stop_details.explanation,
        }

    return {
        "model": model,
        "effort": EFFORT,
        "question": question,
        "answer": text,
        "stop_reason": response.stop_reason,
        "refusal": refusal,
        "input_tokens": response.usage.input_tokens,
        "output_tokens": response.usage.output_tokens,
        "seconds": round(elapsed, 1),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    if not MODELS:
        raise SystemExit("Fill in MODELS at the top of run.py first.")

    client = anthropic.Anthropic()
    questions = load_questions(args.limit)
    print(f"{len(questions)} questions x {len(MODELS)} models")

    in_tok = out_tok = done = skipped = failed = 0

    for model in MODELS:
        out_dir = RAW_DIR / model
        out_dir.mkdir(parents=True, exist_ok=True)

        for row in questions:
            path = out_dir / f"{row['id']}.json"
            if path.exists() and not args.force:
                skipped += 1
                continue

            try:
                result = ask(client, model, row["question"])
            except anthropic.APIError as e:
                # Keep going; one bad question shouldn't lose the whole run.
                print(f"  {model} {row['id']}: FAILED {type(e).__name__}: {e}")
                failed += 1
                continue

            result["id"] = row["id"]
            result["subdomain"] = row["subdomain"]
            result["difficulty"] = row["difficulty"]
            path.write_text(json.dumps(result, indent=2))

            in_tok += result["input_tokens"]
            out_tok += result["output_tokens"]
            done += 1
            flag = f" [{result['stop_reason']}]" if result["stop_reason"] != "end_turn" else ""
            print(f"  {model} {row['id']}: {result['output_tokens']} tok, {result['seconds']}s{flag}")

    print(f"\n{done} saved, {skipped} already present, {failed} failed")
    print(f"tokens: {in_tok} in, {out_tok} out -> {RAW_DIR}")


if __name__ == "__main__":
    main()
