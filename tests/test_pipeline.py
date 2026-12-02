"""Tests for the generator itself. They use a scripted fake LLM, so no API key
or network is needed.   Run with:  pytest -v
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from testgen.pipeline import run_pipeline
from testgen.prompts import extract_code
from testgen.runner import run_tests

SOURCE = "def add(a, b):\n    return a + b\n"


class FakeLLM:
    """Returns pre-scripted replies in order and records the prompts it received."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.prompts = []

    def complete(self, system, user, temperature=0.2):
        self.prompts.append(user)
        return self.replies.pop(0)


GOOD = "```python\nfrom target import add\n\ndef test_add():\n    assert add(1, 2) == 3\n```"
WRONG = "```python\nfrom target import add\n\ndef test_add():\n    assert add(1, 2) == 4\n```"
BROKEN_IMPORT = "```python\nfrom target import missing_fn\n\ndef test_x():\n    assert True\n```"


def test_extract_code_with_fence():
    assert extract_code("Sure!\n```python\nx = 1\n```\nbye") == "x = 1\n"


def test_extract_code_without_fence():
    assert extract_code("x = 1") == "x = 1\n"


def test_runner_passes_good_tests():
    r = run_tests("target", SOURCE, extract_code(GOOD))
    assert r.passed and r.n_passed == 1


def test_runner_reports_failure_output():
    r = run_tests("target", SOURCE, extract_code(WRONG))
    assert not r.passed
    assert "assert" in r.output.lower()


def test_runner_handles_import_error():
    r = run_tests("target", SOURCE, extract_code(BROKEN_IMPORT))
    assert not r.passed


def test_runner_timeout():
    slow = "import time\n\ndef test_slow():\n    time.sleep(5)\n"
    r = run_tests("target", SOURCE, slow, timeout=1)
    assert r.timed_out and not r.passed


def test_pipeline_first_try_success():
    result = run_pipeline(SOURCE, "target", FakeLLM([GOOD]))
    assert result.success and result.first_try_success
    assert result.iterations_used == 0


def test_pipeline_repairs_after_failure():
    llm = FakeLLM([WRONG, GOOD])
    result = run_pipeline(SOURCE, "target", llm)
    assert result.success and not result.first_try_success
    assert result.iterations_used == 1
    # the repair prompt must contain the failing output so the LLM can react to it
    assert "pytest output" in llm.prompts[1]


def test_pipeline_gives_up_after_max_retries():
    llm = FakeLLM([WRONG, WRONG, WRONG])
    result = run_pipeline(SOURCE, "target", llm, max_retries=2)
    assert not result.success
    assert len(result.attempts) == 3
