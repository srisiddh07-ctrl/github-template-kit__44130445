# Placement Readiness Analyzer (AI-02)

**Problem:** score each student's placement readiness, show skill gaps and suggest what to learn.
**Dataset:** `data/student_skills.csv`, 60 synthetic rows.
**Model:** `openai/gpt-oss-20b` (Groq).

## Run
    pip install -r requirements.txt
    copy .env.example .env     (add your key; use cp on Mac/Linux)
    streamlit run app.py

## Score formula
`CGPA*10*0.2 + aptitude*0.3 + coding*0.3 + skill_match*0.2`
Ready: 75+, Nearly: 50 to under 75, Not yet: under 50.

## AI workflow
pandas computes score and gaps -> only role, skills, gaps, band and score are sent with
`prompts/report_prompt.txt` -> output is validated (score, 120 words, 3 steps, skills) ->
invalid output is regenerated, up to 3 tries.

## Responsible AI
No name, gender or ID is sent. Missing skills are computed by code. Data is synthetic.

## Test results
See `test-log.md`.

## Improvement and re-test
TODO: record one real prompt change and its before/after result.

## Live app link
TODO
