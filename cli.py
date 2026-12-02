"""Command-line interface.

Usage:
    python cli.py examples/claims.py                # spec mode (default)
    python cli.py examples/claims.py --mode full    # model sees the whole source
    python cli.py examples/claims.py --retries 3 --out generated_tests

Exit codes: 0 all tests pass, 3 suspected bug (tests from docstring fail), 1 failed, 2 setup error.
"""
import argparse
import sys
from pathlib import Path

from testgen.llm import LLMClient, LLMError
from testgen.pipeline import PASSED, SUSPECTED_BUG, run_pipeline


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Generate pytest tests with an LLM, run them, and report.")
    p.add_argument("file", help="Python file containing the functions to test")
    p.add_argument("--mode", choices=["spec", "full"], default="spec",
                   help="spec: model sees only signatures+docstrings (default); full: sees whole source")
    p.add_argument("--retries", type=int, default=3, help="max repair rounds (default 3)")
    p.add_argument("--out", default="generated_tests", help="output folder")
    p.add_argument("--model", default=None, help="override LLM_MODEL")
    args = p.parse_args(argv)

    path = Path(args.file)
    if not path.exists():
        print(f"File not found: {path}")
        return 2
    source = path.read_text(encoding="utf-8")
    module = path.stem

    try:
        llm = LLMClient(model=args.model)
    except LLMError as e:
        print(e)
        return 2

    print(f"Generating tests for {path} using {llm.model} (mode: {args.mode}) ...")

    def show(attempt):
        label = "generated" if attempt.iteration == 0 else f"repair #{attempt.iteration}"
        print(f"  [{label}] {attempt.result.summary}")

    try:
        result = run_pipeline(source, module, llm, max_retries=args.retries,
                              on_attempt=show, mode=args.mode)
    except LLMError as e:
        print(f"LLM error: {e}")
        return 1

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"test_{module}.py"
    out_file.write_text(result.final.tests, encoding="utf-8")

    for w in result.warnings:
        print(f"  NOTE: {w}")

    if result.status == PASSED:
        print(f"\nSUCCESS after {result.iterations_used} repair round(s). Saved to {out_file}")
        if result.mode == "full":
            print("Reminder: in full mode, passing tests may just mirror the code's behavior.")
        else:
            print("Reminder: review the assertions; passing tests are not proof of correct tests.")
        return 0
    if result.status == SUSPECTED_BUG:
        print(f"\nSUSPECTED BUG: tests written from the docstring fail against the code.")
        for t in result.failing_tests:
            print(f"  - {t}")
        print(f"Tests saved to {out_file}. Review each failure: either the code violates its "
              "docstring (fix the code), or the test misread the docstring (fix the test).")
        return 3
    print(f"\nStill failing after {args.retries} repair rounds. Last attempt saved to {out_file}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
