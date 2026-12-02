# Python Unit Test Generator

A tool that uses an LLM to write pytest unit tests for Python code, **runs them for real**,
and feeds any failures back to the LLM so it can repair its own tests (up to N rounds).

> Generating tests is easy. Knowing whether they are *valid* is the hard part, so this tool
> validates every generated test file by executing it.

## How it works

```
 your .py file
      |
      v
 [1] Generate  -- LLM writes pytest tests
      |
      v
 [2] Run       -- pytest executes them in a temp dir (timeout, no API key in env)
      |
   pass? --yes--> save tests/test_<module>.py
      |no
      v
 [3] Repair    -- LLM gets: code + failing tests + pytest output --> fixed tests
      |
      +--> back to [2], at most --retries times
```

## Two modes

| Mode | What the model sees | When tests fail |
|---|---|---|
| `spec` (default) | Only signatures + docstrings (function bodies are stripped) | Reported as a **suspected bug** for human review. Not auto-repaired. |
| `full` | The whole source | Failures are fed back and "repaired" automatically |

**Why spec mode exists.** In a bug experiment (see Findings) the model saw the code, copied
the code's actual behavior into its expected values, and reported "all tests pass" even though the
code contradicted its own docstring. Spec mode removes that shortcut: expected values must come from
documented intent, and a failing test is treated as evidence about the code, not as something to
be talked away. Technical errors (syntax, imports, timeouts) are still repaired automatically.
Both modes also reject any repair that adds `xfail`/`skip` markers.

Trade-off: spec mode only tests what the docstrings promise. Functions without a docstring are
skipped (with a note), and a vague docstring produces vague tests.

Key files:

| File | Purpose |
|---|---|
| `testgen/llm.py` | tiny client for any OpenAI-compatible API (Groq, Gemini, OpenRouter...) |
| `testgen/prompts.py` | generate and fix prompts, plus code-block extraction |
| `testgen/runner.py` | runs pytest in a temp directory with timeout, parses result |
| `testgen/pipeline.py` | the generate -> run -> repair loop |
| `cli.py` / `app.py` | command-line and Streamlit interfaces |
| `benchmark.py` | runs all `examples/` and prints a results table |

## Setup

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
and `LLM_MODEL` to a current Gemini model name.

## Usage

```bash
python cli.py examples/claims.py          # CLI (spec mode); add --mode full for the old behavior
python inspect_run.py experiments/claims_buggy.py   # detailed view of every attempt
streamlit run app.py                      # web UI
python benchmark.py --markdown results.md # results table for all examples
pytest -v                                 # tests for this project (no API key needed)
```

## Results

_Run `python benchmark.py --markdown results.md` and paste your table here, noting the mode,
model and date. LLM output varies between runs, so report it as one run, not a fixed score._

## Findings: bug experiment

`experiments/claims_buggy.py` is `examples/claims.py` with one change: `<=` became `<` in
`is_timely_filing`, so the code contradicts its docstring ("exactly on the limit day is still timely").

- **Full mode, run 1:** correct boundary tests failed (bug detected), but a later repair round
  made the failure disappear and the run ended "all tests pass" with the bug still present.
- **Full mode, run 2:** the model copied the buggy behavior into the expected values
  (`(90, 90, False)  # exactly on limit (not timely)`), so all 26 tests passed immediately.
- **Spec mode:** _(fill in after running `python inspect_run.py experiments/claims_buggy.py` a few times)_
- **No-docstring variant** (`experiments/claims_buggy_nodoc.py`): _(fill in; expected to be missed,
  because with no documented intent there is nothing to test the boundary against)_

Takeaway: passing generated tests show agreement with the code, not correctness. Tests are
only as trustworthy as the independent source of truth they were derived from.

## Limitations (please read)

- **Passing tests do not prove correct tests.** In `full` mode the LLM may write tests that encode
  a bug. `spec` mode reduces this by hiding the implementation, but a human must still review assertions,
  and the model can still misread or miscalculate from a docstring (false alarms are possible).
- Works best on small, pure functions. Code depending on databases, network, or global state
  needs mocking this tool does not attempt.
- The runner executes LLM-written code in a temp directory with a timeout. It is **not** a
  secure sandbox. Run untrusted code inside a container.
- Output quality depends on the model; free-tier models may need more repair rounds.

## Ideas for next steps

- Measure coverage (`pytest-cov`) and feed uncovered lines back to the LLM.
- Mutation testing (e.g. `mutmut`) to check whether the tests actually catch bugs.
- Run the runner inside Docker for real isolation.
- Add a GitHub Action that suggests tests for functions added in a pull request.
