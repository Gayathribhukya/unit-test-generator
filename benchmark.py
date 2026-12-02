"""Run the pipeline over every file in examples/ and print a results table.

    python benchmark.py
    python benchmark.py --mode full --markdown results_full.md
"""
import argparse
import time
from pathlib import Path

from testgen.llm import LLMClient
from testgen.pipeline import PASSED, SUSPECTED_BUG, run_pipeline

LABELS = {PASSED: "PASS", SUSPECTED_BUG: "SUSPECTED BUG", "failed": "FAILED"}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dir", default="examples")
    p.add_argument("--mode", choices=["spec", "full"], default="spec")
    p.add_argument("--retries", type=int, default=3)
    p.add_argument("--markdown", default=None, help="also write the table to this file")
    args = p.parse_args()

    llm = LLMClient()
    rows = []
    for f in sorted(Path(args.dir).glob("*.py")):
        print(f"Running {f.name} ...")
        try:
            r = run_pipeline(f.read_text(encoding="utf-8"), f.stem, llm,
                             max_retries=args.retries, mode=args.mode)
            rows.append((f.name, r.first_try_success, LABELS[r.status],
                         r.iterations_used, r.final.result.summary))
        except Exception as e:  # infrastructure error, not a test result
            rows.append((f.name, False, "ERROR", 0, f"error: {str(e)[:60]}"))
        time.sleep(20)  # stay under tokens-per-minute limits

    n = len(rows)
    ok = sum(1 for r in rows if r[2] == "PASS")
    lines = [f"Model: {llm.model}  |  Mode: {args.mode}", "",
             "| File | First try | Outcome | Repair rounds | Detail |",
             "|---|---|---|---|---|"]
    for name, ft, outcome, it, summ in rows:
        lines.append(f"| {name} | {'yes' if ft else 'no'} | {outcome} | {it} | {summ} |")
    lines += ["", f"Pass: {ok}/{n}"]
    table = "\n".join(lines)
    print("\n" + table)
    if args.markdown:
        Path(args.markdown).write_text(table + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
