"""Show every attempt in detail, including failing output and the final tests.

    python inspect_run.py experiments/claims_buggy.py            # spec mode
    python inspect_run.py experiments/claims_buggy.py full       # full mode
"""
import sys
from pathlib import Path

from testgen.llm import LLMClient
from testgen.pipeline import run_pipeline

path = Path(sys.argv[1])
mode = sys.argv[2] if len(sys.argv) > 2 else "spec"
result = run_pipeline(path.read_text(encoding="utf-8"), path.stem, LLMClient(), mode=mode)

for a in result.attempts:
    print("=" * 70)
    print(f"ATTEMPT {a.iteration}: {a.result.summary}")
    if not a.result.passed:
        print(a.result.output)
for w in result.warnings:
    print("NOTE:", w)
print("=" * 70)
print(f"MODE: {result.mode}   STATUS: {result.status.upper()}")
if result.failing_tests:
    print("Failing tests:", *result.failing_tests, sep="\n  - ")
print("=" * 70)
print(result.final.tests)
