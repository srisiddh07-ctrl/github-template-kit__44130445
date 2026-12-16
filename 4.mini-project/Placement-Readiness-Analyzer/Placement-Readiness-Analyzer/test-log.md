# Test Log — Placement Readiness Analyzer

Test command:

```powershell
python -m unittest discover -s tests -v
```

Actual execution date: 2026-12-14

| # | Test case | Expected result | Actual result |
|---|---|---|---|
| 1 | Upload valid sample CSV (60 rows) | Data loads and scores calculate | PASS |
| 2 | Upload an empty CSV | Clear empty-file error | PASS |
| 3 | Remove a required column | Clear missing-column error | PASS |
| 4 | Duplicate student IDs | Clear uniqueness error | PASS |
| 5 | CGPA above 10 | Validation error | PASS |
| 6 | Aptitude score above 100 | Validation error | PASS |
| 7 | Coding score below 0 | Validation error | PASS |
| 8 | Empty student skills | All role skills appear as missing | PASS |
| 9 | Unknown target role | Clear unsupported-role error | PASS |
| 10 | Exact readiness formula | Formula produces 81.0 for test row | PASS |
| 11 | CSV download | Downloaded CSV contains calculated columns | PASS |
| 12 | Readiness 49.99 | Enrollment status is Cannot be enrolled | PASS |
| 13 | Readiness 50 | Enrollment status is Can be enrolled | PASS |
| 14 | Groq API failure | Clear SDK error; no crash | PASS |
| 15 | Groq timeout | Clear timeout error; no crash | PASS |
| 16 | Invalid AI JSON | Invalid response rejected | PASS |
| 17 | AI score mismatch | Conflicting score rejected | PASS |
| 18 | Valid AI JSON | Exactly three valid learning steps returned | PASS |

Summary: 18 tests executed, 18 passed, 0 failed.

## Runtime verification

The Streamlit entry point was started with:

```powershell
python -m streamlit run app.py --server.headless true --server.port 8501
```

Observed:

- Streamlit server returned HTTP 200.
- The sample dataset loaded 60 records.
- Overview metrics showed 60 total, average 69.1%, 17 ready, 40 nearly, and
  3 not-yet-ready.
- Readiness distribution and branch-wise charts rendered.
- Individual student details displayed CGPA, aptitude, coding, readiness,
  category, existing skills, matched skills, and missing skills.
- The missing Groq key path displayed a clear error and did not crash.
- The Groq account's available model list was queried.
- `llama-3.3-70b-versatile` was rejected by the account with model-not-found.
- `.env` was changed to `openai/gpt-oss-20b`, which is available to the key.
- The app was restarted and the AI button generated a report and exactly
  three learning steps successfully.

## Prompt improvement and retest

Prompt improvement:

- Moved the prompt to `prompts/readiness_prompt.txt`.
- Added explicit selected-student facts placeholders.
- Added exact JSON schema, 120-word limit, allowed-role skill rule, and
  score-conflict verification.

Retest:

- Ran all 16 automated tests after the prompt change.
- 16 passed, 0 failed.
- No pre-change baseline was available, so before/after pass-rate improvement
  is not claimed.

## Responsible AI checks

- [x] No real personal or confidential student data used.
- [x] Recommendations do not depend on name or gender.
- [x] Missing skills are computed from the selected role's skill list.
- [x] Readiness score is calculated by Pandas, never by Groq.
- [x] AI output is validated before display.
- [x] API credentials are not hardcoded.
