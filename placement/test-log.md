# Test log
Offline logic tests run on 2026-12-16. AI output was simulated; live Groq and UI tests are not yet run.

| # | Test | Result |
|---|---|---|
| 1 | Sample CSV scores all 60 rows | PASS |
| 2 | Formula: 8 CGPA, 80, 80, 2/5 skills = 72 | PASS |
| 3 | Empty skills: all 5 missing | PASS |
| 4 | Unknown role flagged | PASS |
| 5 | Missing column rejected | PASS |
| 6 | Empty data rejected | PASS |
| 7 | CGPA 11 rejected | PASS |
| 8 | Missing skills absent from input | PASS |
| 9 | Valid AI output (simulated) accepted | PASS |
| 10 | Changed score (simulated) rejected | PASS |
| 11 | Report over 120 words (simulated) rejected | PASS |
