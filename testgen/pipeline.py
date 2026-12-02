"""The generate -> run -> repair loop, with guards against hiding real bugs.

Two modes:
  spec (default): the model sees only signatures + docstrings. Expected values come
      from documented intent. If the generated tests FAIL against the code, that is
      reported as a SUSPECTED BUG for a human to review. It is never auto-"repaired",
      because a repair would let the model rewrite expectations to match the code.
      Only technical errors (syntax/import/timeout) are repaired automatically.
  full: the model sees the whole source and failures are repaired automatically.
      Convenient, but tests may simply mirror the code's current behavior.

Both modes reject a repair that adds xfail/skip markers (a way of silencing failures).
"""
import re
from dataclasses import dataclass, field
from typing import List, Optional

from .prompts import (SYSTEM, build_fix_prompt, build_generate_prompt,
                      build_spec_fix_prompt, build_spec_generate_prompt, extract_code)
from .runner import RunResult, run_tests
from .spec import extract_spec

_SILENCERS = re.compile(r"\b(xfail|skip|skipif)\b")

PASSED, SUSPECTED_BUG, FAILED = "passed", "suspected_bug", "failed"


@dataclass
class Attempt:
    iteration: int          # 0 = first generation, 1+ = repair rounds
    tests: str
    result: RunResult


@dataclass
class PipelineResult:
    module: str
    mode: str = "full"
    status: str = FAILED
    attempts: List[Attempt] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    @property
    def final(self) -> Optional[Attempt]:
        return self.attempts[-1] if self.attempts else None

    @property
    def success(self) -> bool:
        return self.status == PASSED

    @property
    def first_try_success(self) -> bool:
        return bool(self.attempts and self.attempts[0].result.passed)

    @property
    def iterations_used(self) -> int:
        return len(self.attempts) - 1  # number of repair rounds

    @property
    def failing_tests(self) -> List[str]:
        return self.final.result.failing_tests if self.final else []


def _silences_failures(new_tests: str, old_tests: str) -> bool:
    return bool(_SILENCERS.search(new_tests)) and not _SILENCERS.search(old_tests)


def run_pipeline(source: str, module: str, llm, max_retries: int = 3,
                 timeout: int = 30, on_attempt=None, mode: str = "spec") -> PipelineResult:
    """Generate tests for `source`, run them, and handle failures.

    `llm` is any object with .complete(system, user) -> str.
    `on_attempt(attempt)` is an optional callback (used for live UI updates).
    """
    result = PipelineResult(module=module, mode=mode)
    spec = None

    if mode == "spec":
        spec = extract_spec(source)
        if not spec.documented:
            result.warnings.append(
                "No docstrings found, so there is no documented intent to test against. "
                "Falling back to full-source mode (tests may mirror current behavior).")
            mode = result.mode = "full"
        elif spec.undocumented:
            result.warnings.append(
                "No tests requested for functions without a docstring: "
                + ", ".join(spec.undocumented))

    if mode == "spec":
        prompt = build_spec_generate_prompt(module, spec.text)
    else:
        prompt = build_generate_prompt(module, source)
    tests = extract_code(llm.complete(SYSTEM, prompt))

    for i in range(max_retries + 1):
        run = run_tests(module, source, tests, timeout=timeout)
        result.attempts.append(Attempt(iteration=i, tests=tests, result=run))
        if on_attempt:
            on_attempt(result.attempts[-1])

        if run.passed:
            result.status = PASSED
            break

        assertion_failures = run.returncode == 1 and not run.timed_out
        if mode == "spec" and assertion_failures:
            # Tests derived from the docstring disagree with the code.
            result.status = SUSPECTED_BUG
            break
        if i == max_retries:
            result.status = FAILED
            break

        if mode == "spec":
            fix_prompt = build_spec_fix_prompt(module, spec.text, tests, run.output)
        else:
            fix_prompt = build_fix_prompt(module, source, tests, run.output)
        new_tests = extract_code(llm.complete(SYSTEM, fix_prompt))

        if _silences_failures(new_tests, tests):
            result.warnings.append(
                "Rejected a repair that added xfail/skip markers (it would hide failures).")
            result.status = SUSPECTED_BUG if assertion_failures else FAILED
            break
        tests = new_tests

    return result
