"""Tests for docstring-only (spec) mode. Uses a scripted fake LLM, so no API key needed."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from testgen.pipeline import FAILED, PASSED, SUSPECTED_BUG, run_pipeline
from testgen.spec import extract_spec

CORRECT = '''def is_timely_filing(days_since_service, limit_days=90):
    """Return True if a claim is filed within the limit.
    A claim filed exactly on the limit day is still timely."""
    return days_since_service <= limit_days
'''

BUGGY = CORRECT.replace("<=", "<")

# Tests derived from the docstring (what a good model does in spec mode)
DOCSTRING_TESTS = """```python
from claims import is_timely_filing

def test_before_limit():
    assert is_timely_filing(89) is True

def test_exactly_on_limit_is_timely():
    assert is_timely_filing(90) is True

def test_after_limit():
    assert is_timely_filing(91) is False
```"""


class FakeLLM:
    def __init__(self, replies):
        self.replies = list(replies)
        self.prompts = []

    def complete(self, system, user, temperature=0.2):
        self.prompts.append(user)
        return self.replies.pop(0)


def test_spec_hides_implementation_but_keeps_docstring():
    spec = extract_spec(BUGGY)
    assert "is_timely_filing" in spec.text
    assert "exactly on the limit day" in spec.text
    assert "days_since_service < limit_days" not in spec.text
    assert spec.documented == ["is_timely_filing"]


def test_prompt_sent_to_llm_contains_no_implementation():
    llm = FakeLLM([DOCSTRING_TESTS])
    run_pipeline(BUGGY, "claims", llm)
    assert "days_since_service < limit_days" not in llm.prompts[0]
    assert "exactly on the limit day" in llm.prompts[0]


def test_docstring_tests_pass_on_correct_code():
    result = run_pipeline(CORRECT, "claims", FakeLLM([DOCSTRING_TESTS]))
    assert result.status == PASSED and result.success


def test_buggy_code_is_flagged_not_repaired():
    llm = FakeLLM([DOCSTRING_TESTS])  # a second reply would raise IndexError
    result = run_pipeline(BUGGY, "claims", llm)
    assert result.status == SUSPECTED_BUG and not result.success
    assert len(llm.prompts) == 1  # no repair attempt was made
    assert any("test_exactly_on_limit_is_timely" in t for t in result.failing_tests)


def test_technical_error_is_still_repaired():
    broken = "```python\nfrom claims import not_a_real_name\n\ndef test_x():\n    assert True\n```"
    llm = FakeLLM([broken, DOCSTRING_TESTS])
    result = run_pipeline(CORRECT, "claims", llm)
    assert result.status == PASSED and result.iterations_used == 1


def test_no_docstrings_falls_back_to_full_mode_with_warning():
    src = "def add(a, b):\n    return a + b\n"
    good = "```python\nfrom m import add\n\ndef test_add():\n    assert add(1, 2) == 3\n```"
    result = run_pipeline(src, "m", FakeLLM([good]))
    assert result.mode == "full" and result.status == PASSED
    assert any("No docstrings" in w for w in result.warnings)


def test_undocumented_functions_are_noted():
    src = CORRECT + "\ndef helper(x):\n    return x\n"
    result = run_pipeline(src, "claims", FakeLLM([DOCSTRING_TESTS]))
    assert any("helper" in w for w in result.warnings)


def test_full_mode_rejects_xfail_repairs():
    src = "def add(a, b):\n    return a + b\n"
    wrong = "```python\nfrom m import add\n\ndef test_add():\n    assert add(1, 2) == 4\n```"
    hidden = ("```python\nimport pytest\nfrom m import add\n\n@pytest.mark.xfail\n"
              "def test_add():\n    assert add(1, 2) == 4\n```")
    result = run_pipeline(src, "m", FakeLLM([wrong, hidden]), mode="full")
    assert not result.success
    assert "xfail" not in result.final.tests          # the silencing repair was discarded
    assert any("xfail" in w for w in result.warnings)
