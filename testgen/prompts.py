"""Prompts and response parsing for the generate and fix steps."""
import re

SYSTEM = (
    "You are a senior Python engineer who writes precise pytest unit tests. "
    "Reply with ONE Python code block and nothing else."
)

GENERATE_TEMPLATE = """Write a pytest test file for the module below.

Rules:
- Import from the module with: from {module} import <names>
- Use plain pytest functions (test_*). Use pytest.mark.parametrize where it helps.
- Cover: normal cases, edge cases (empty, zero, negative, None, large values),
  and invalid input (use pytest.raises ONLY if the code clearly raises).
- Base expected values on what the code's docstring and logic say it SHOULD do.
  Work each expected value out by hand; do not guess.
- No network, no file I/O, no randomness, no sleeping.
- Output only one ```python code block.

Module `{module}`:
```python
{source}
```
"""

FIX_TEMPLATE = """Your pytest file failed when run. Fix the TESTS.

Rules:
- Do NOT change the module under test.
- If a test failed because your expected value was wrong, correct the expectation
  by re-reading the code carefully.
- If a test failed because the code seems genuinely buggy versus its docstring,
  keep the correct expectation and add a comment `# POSSIBLE BUG:` above that test.
- Fix import errors and syntax errors too.
- Output the COMPLETE corrected test file in one ```python code block.

Module `{module}`:
```python
{source}
```

Current tests:
```python
{tests}
```

pytest output:
```
{output}
```
"""


SPEC_GENERATE_TEMPLATE = """Write a pytest test file for the module `{module}`.

You are shown ONLY the public signatures and docstrings, not the implementation.
Treat each docstring as the contract. Your job is to test that the code honors it.

Rules:
- Import from the module with: from {module} import <names>
- Use plain pytest functions (test_*). Use pytest.mark.parametrize where it helps.
- Every expected value must follow from the DOCSTRING. Work each one out by hand.
- If a docstring does not say what happens in some situation (for example None
  input or a type it doesn't mention), DO NOT test that situation.
- Cover the documented normal cases, boundaries mentioned in the docstring
  (including "exactly on the limit" style statements), and documented errors
  (use pytest.raises only for errors the docstring says are raised).
- Never use pytest.mark.xfail or pytest.mark.skip.
- No network, no file I/O, no randomness, no sleeping.
- Output only one ```python code block.

Specification:
```python
{spec}
```
"""

SPEC_FIX_TEMPLATE = """Your pytest file for module `{module}` could not run because of a
technical error (syntax error, import error, or timeout), not because of a wrong
expected value. Fix ONLY that technical problem.

Rules:
- Keep every test and every expected value exactly as it is.
- Do not add pytest.mark.xfail or pytest.mark.skip.
- Output the COMPLETE corrected test file in one ```python code block.

Specification (signatures and docstrings only):
```python
{spec}
```

Current tests:
```python
{tests}
```

pytest output:
```
{output}
```
"""


def build_spec_generate_prompt(module: str, spec: str) -> str:
    return SPEC_GENERATE_TEMPLATE.format(module=module, spec=spec)


def build_spec_fix_prompt(module: str, spec: str, tests: str, output: str) -> str:
    if len(output) > 4000:
        output = output[:2000] + "\n...[truncated]...\n" + output[-2000:]
    return SPEC_FIX_TEMPLATE.format(module=module, spec=spec, tests=tests, output=output)


def build_generate_prompt(module: str, source: str) -> str:
    return GENERATE_TEMPLATE.format(module=module, source=source)


def build_fix_prompt(module: str, source: str, tests: str, output: str) -> str:
    # Keep the error output bounded so we don't blow the context window.
    if len(output) > 4000:
        output = output[:2000] + "\n...[truncated]...\n" + output[-2000:]
    return FIX_TEMPLATE.format(module=module, source=source, tests=tests, output=output)


_FENCE = re.compile(r"```(?:python|py)?\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)


def extract_code(response: str) -> str:
    """Pull the first fenced code block out of an LLM reply.

    Falls back to the raw text if the model forgot the fences.
    """
    m = _FENCE.search(response)
    code = m.group(1) if m else response
    return code.strip() + "\n"
