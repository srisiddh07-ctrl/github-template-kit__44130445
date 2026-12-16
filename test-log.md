# Test Log — Placement Readiness Analyzer

Run these tests before submission. Replace `NOT RUN` with the actual result and add notes. Do not claim a test passed until you have executed it.

| # | Test case | Expected result | Actual result |
|---|---|---|---|
| 1 | Upload valid sample CSV (60 rows) | Data loads and scores calculate | NOT RUN |
| 2 | Upload an empty CSV | Clear empty-file/read error | NOT RUN |
| 3 | Remove a required column | Clear missing-column error | NOT RUN |
| 4 | Use 49 valid records | Data processes and warns below 50 rows | NOT RUN |
| 5 | Empty skills cell | Processes; all required role skills appear as missing | NOT RUN |
| 6 | Unknown target role | Clear unsupported-role error | NOT RUN |
| 7 | CGPA below 0 or above 10 | Validation error | NOT RUN |
| 8 | Aptitude or coding score outside 0–100 | Validation error | NOT RUN |
| 9 | Filter by branch and readiness band | Only matching rows display | NOT RUN |
| 10 | Groq key missing or API unavailable | Clear AI error; Pandas results remain visible | NOT RUN |
| 11 | AI returns malformed JSON | Invalid response rejected with message | NOT RUN |
| 12 | Download batch summary | CSV downloads with calculated columns | NOT RUN |

## Prompt improvement and retest

- Original prompt version: `prompts/readiness_prompt.txt`.
- Record one specific prompt change here.
- Run the same AI test before and after the change.
- Record whether the change improved relevance, format compliance, or neither.

## Responsible AI checks

- [ ] No real personal or confidential student data used.
- [ ] Recommendations do not depend on name or gender.
- [ ] Missing skills are computed from the selected role's skill list and uploaded skills.
- [ ] Readiness score is calculated by Pandas, never by Groq.
- [ ] AI output is validated before display.
