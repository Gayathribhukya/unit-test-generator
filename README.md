# Python Unit Test Generator

A tool that uses an LLM to write pytest unit tests for Python code, **runs them for real**, and
reports what happens. Its default mode hides the implementation from the model, so tests are
written from the documented behavior (docstrings) and a failing test is flagged as a
**suspected bug** instead of being quietly "repaired".

> Generating tests is easy. Knowing whether they are *valid* is the hard part, so every
> generated test file is executed, and the results are never taken on faith.

## How it works

```
 your .py file
      |
      v
 [1] Generate  -- LLM writes pytest tests
      |           spec mode: sees only signatures + docstrings
      |           full mode: sees the whole source
      v
 [2] Run       -- pytest executes them in a temp dir (timeout, no API key in env)
      |
      +-- all pass ----------------> PASSED, save the test file
      |
      +-- syntax/import/timeout ---> [3] Repair (LLM fixes the technical error), back to [2]
      |
      +-- assertions fail
            spec mode: SUSPECTED BUG, reported for human review (not auto-repaired)
            full mode: [3] Repair (LLM edits the tests), back to [2]
```

## Two modes

| Mode | What the model sees | When assertions fail |
|---|---|---|
| `spec` (default) | Only signatures + docstrings (function bodies are stripped) | Reported as a **suspected bug** for human review. Not auto-repaired. |
| `full` | The whole source | Failures are fed back and "repaired" automatically |

**Why spec mode exists.** In a bug experiment (see Findings) the model, shown the code, copied the
code's actual behavior into its expected values and reported "all tests pass" even though the code
contradicted its own docstring. Spec mode removes that shortcut: expected values must come from
documented intent, and a failing test is treated as evidence about the code, not something to be
talked away. Technical errors (syntax, imports, timeouts) are still repaired automatically. Both
modes reject any repair that adds `xfail`/`skip` markers, which would silence failures.

**Trade-off.** Spec mode only tests what the docstrings promise. Functions without a docstring are
skipped (with a note), and a vague docstring produces vague tests.

## Key files

| File | Purpose |
|---|---|
| `testgen/llm.py` | small client for any OpenAI-compatible API (Groq, Gemini, OpenRouter...) with rate-limit handling |
| `testgen/spec.py` | strips function bodies, keeping signatures and docstrings (uses `ast`) |
| `testgen/prompts.py` | generate and fix prompts for both modes, plus code-block extraction |
| `testgen/runner.py` | runs pytest in a temp directory with a timeout, parses the result |
| `testgen/pipeline.py` | the generate -> run -> report/repair loop and its guards |
| `cli.py` / `app.py` | command-line and Streamlit interfaces |
| `benchmark.py` | runs everything in `examples/` and prints a results table |
| `inspect_run.py` | shows every attempt in detail, including failing output |
| `experiments/` | seeded-bug files used for the experiment below |
| `tests/` | tests for the tool itself (scripted fake LLM, no API key needed) |

## Setup

Requires Python 3.9+ (the spec extractor uses `ast.unparse`).

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

export LLM_API_KEY="your-key"        # Windows PowerShell: $env:LLM_API_KEY="your-key"
# optional:
# export LLM_BASE_URL="https://api.groq.com/openai/v1"
# export LLM_MODEL="openai/gpt-oss-120b"
```

Free keys: [Groq](https://console.groq.com) or [Google AI Studio](https://aistudio.google.com).
For Gemini set `LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai`
and `LLM_MODEL` to a current Gemini model name. Provider model names change over time; if you get a
404, check the provider's current model list.

## Usage

```bash
python cli.py examples/claims.py                    # spec mode; add --mode full for the other mode
python inspect_run.py experiments/claims_buggy.py   # detailed view of every attempt
streamlit run app.py                                # web UI
python benchmark.py --markdown results.md           # results table for all examples
pytest -v                                           # tests for this project (no API key needed)
```

## Results

Model: `openai/gpt-oss-120b`, spec mode, 4 small example modules, one benchmark run. LLM output
varies between runs, so treat this as a snapshot and not a fixed score.

| File | First try | Outcome | Repair rounds | Detail |
|---|---|---|---|---|
| claims.py | yes | PASS | 0 | 23 passed |
| list_utils.py | yes | PASS | 0 | 21 passed |
| math_utils.py | yes | PASS | 0 | 31 passed |
| string_utils.py | yes | PASS | 0 | 24 passed |

Pass: 4/4 in this run. Test counts vary from run to run.

## Findings: seeded-bug experiment

`experiments/claims_buggy.py` is `examples/claims.py` with one change: `<=` became `<` in
`is_timely_filing`, so the code contradicts its docstring ("exactly on the limit day is still timely").

- **Full mode:** the bug was hidden in 2 of 2 runs (both before I added the `xfail`/`skip` guard). In one,
  a repair round made the failing boundary test stop failing; in the other, the model copied the buggy
  behavior into its expected values (`(90, 90, False)  # exactly on limit (not timely)`) and all tests
  passed immediately.
- **Spec mode:** the bug was flagged in 3 of 3 runs. The boundary tests (`days == limit`, expected
  `True`) failed and the run ended as `SUSPECTED_BUG` with no repair attempt.
- **No-docstring variant** (`experiments/claims_buggy_nodoc.py`, the boundary sentence removed):
  flagged in 3 of 3 runs. The model read "within the limit" as including the limit day. That is a
  reasonable reading but not a documented one, and different wording could have produced tests that
  match the bug.
- **False alarms on correct code.** Spec mode sometimes flags tests that are wrong, not the code.
  Two examples: in one run the model computed 36.71 for a case where the correct value was 35.79
  (`patient_responsibility`, which was unmodified), and in one flagged run on `string_utils.py` four
  `truncate` expectations were 2 characters short, where the docstring only said "at most max_len
  characters". `string_utils.py` was flagged in 3 of 8 runs before I tightened that docstring (I only
  inspected one of those failures) and in 0 of 6 runs afterwards. A flag means "review this", not
  "this is a bug".

Example output from a spec-mode run on the seeded-bug file:

```
E   assert False is True
E    +  where False = is_timely_filing(90, limit_days=90)
MODE: spec   STATUS: SUSPECTED_BUG
Failing tests:
  - test_claims_buggy.py::test_is_timely_filing[90-90-True]
  - test_claims_buggy.py::test_is_timely_filing[120-120-True]
```

**Takeaway.** Passing generated tests show agreement with the code, not correctness. Tests are only
as trustworthy as the independent source of truth they were derived from.

These are small samples from one model on four small modules, so they are observations and not benchmarks.

## Limitations

- **Passing tests do not prove correct tests.** In `full` mode the LLM may encode a bug as expected
  behavior. `spec` mode reduces this, but a human must still review the assertions.
- **Some generated tests repeat the function's own formula** (for example an expected value written
  as `round(200.0 + (1000.0 - 200.0) * 0.2, 2)`), which cannot catch a wrong formula. Hand-computed
  literals are stronger.
- Spec mode needs useful docstrings. Undocumented behavior is not tested, and an ambiguous docstring
  can cause false alarms.
- Works best on small, pure functions. Code depending on databases, network, or global state needs
  mocking that this tool does not attempt.
- The example modules are small and were written for this project, so results may not transfer to real codebases.
- The runner executes LLM-written code in a temp directory with a timeout. It is **not** a secure
  sandbox. Run untrusted code inside a container.

## Ideas for next steps

- Require literal expected values in the prompt and check for formula re-implementation.
- Measure coverage (`pytest-cov`) and feed uncovered lines back to the LLM.
- Mutation testing (e.g. `mutmut`) to check whether the tests actually catch bugs.
- Run the runner inside Docker for real isolation.
- Add a GitHub Action that suggests tests for functions added in a pull request.