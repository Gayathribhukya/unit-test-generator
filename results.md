Model: openai/gpt-oss-120b  |  Mode: spec

| File | First try | Outcome | Repair rounds | Detail |
|---|---|---|---|---|
| claims.py | yes | PASS | 0 | 24 passed |
| list_utils.py | yes | PASS | 0 | 22 passed |
| math_utils.py | yes | PASS | 0 | 36 passed |
| string_utils.py | no | SUSPECTED BUG | 0 | some tests failed (26 passed, 1 failed) |

Pass: 3/4
