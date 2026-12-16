# Placement Readiness Analyzer

A complete Streamlit mini-project that analyzes a student's placement readiness
from academic, aptitude, coding, and technical-skill data. It identifies
role-specific skill gaps and uses Groq generative AI to create a short,
encouraging report and a three-step learning path.

## Problem statement

Students often do not know how their CGPA, aptitude, coding ability, and
technical skills combine for a selected target role. This application turns
uploaded CSV records into deterministic readiness scores, identifies only the
missing skills that are actually required by the selected role, and adds
personalized learning suggestions through Groq AI.

## Current features

- Upload a CSV or load the included 60-record synthetic sample.
- Validate required columns, empty files, duplicate IDs, numeric ranges,
  empty branch/role values, and unsupported target roles.
- Calculate every readiness score with Pandas.
- Compare semicolon-separated student skills with role requirements.
- Display overview metrics, readiness distribution, branch analysis,
  category filters, leaderboard, and CSV download.
- Display average CGPA, aptitude, coding, and skill-match scores.
- Display complete individual student details and matched/missing skills.
- Show “Cannot be enrolled” when readiness is below 50 and “Can be enrolled”
  when readiness is 50 or above.
- Display missing role skills as courses to study.
- Generate a maximum-120-word Groq report and exactly three learning steps.
- Reject malformed AI JSON, invalid learning steps, API failures, timeouts,
  and conflicting AI readiness scores.

## Dataset

The included file is:

`data/student_skills.csv`

It contains 60 synthetic records and is not based on real student identities.
The required columns are:

```text
student_id,branch,cgpa,aptitude_score,coding_score,skills,target_role
```

`skills` is semicolon-separated, for example:

```text
Python;SQL;Git
```

The supported target roles and required skills are:

| Target role | Required skills |
|---|---|
| Software Developer | Python, Java, SQL, Git, DSA |
| Data Analyst | Python, SQL, Excel, Power BI, Statistics |
| Web Developer | HTML, CSS, JavaScript, React, Git |
| Embedded Engineer | C, C++, Microcontrollers, Embedded C, UART |
| Mechanical Design Engineer | AutoCAD, SolidWorks, Engineering Drawing, GD&T, ANSYS |

Unknown roles are rejected. The application never invents a missing skill.

## Technology stack

- Python 3.10+
- Streamlit
- Pandas
- Official Groq Python SDK
- python-dotenv
- GitHub

## Readiness formula

The score is calculated only by Pandas:

```text
CGPA percentage = CGPA / 10 × 100
Skill match = matched required skills / required role skills × 100

Readiness =
  (CGPA percentage × 20%)
  + (Aptitude score × 30%)
  + (Coding score × 30%)
  + (Skill match × 20%)
```

Equivalent implementation:

```text
(CGPA × 10 × 0.20)
+ (Aptitude × 0.30)
+ (Coding × 0.30)
+ (Skill match × 0.20)
```

Weights:

- CGPA: 20%
- Aptitude: 30%
- Coding: 30%
- Technical skill match: 20%

Categories:

- Ready: 75–100
- Nearly: 50–74.99
- Not yet: below 50

Enrollment status:

- Cannot be enrolled: readiness below 50
- Can be enrolled: readiness 50 or above

The formula is deterministic and is never calculated or changed by Groq.

## Skill matching methodology

1. Normalize both the student's skills and role requirements by trimming spaces
   and comparing case-insensitively.
2. Split the student's `skills` field on semicolons.
3. Compare the normalized skills with the selected role's fixed required list.
4. Return matched skills, missing skills, and a percentage.
5. Empty skill fields produce all role skills as missing.

The application does not infer or generate additional role requirements.

## Groq AI workflow

The app reads `GROQ_API_KEY` and `GROQ_MODEL` from `.env` or Streamlit
Secrets. The default model is:

```text
openai/gpt-oss-20b
```

The AI request sends only the selected student's relevant facts:

- Target role
- CGPA
- Aptitude score
- Coding score
- Existing skills
- Pandas-computed missing skills
- Pandas-computed category and score for verification
- Allowed role skills

It never sends the complete CSV. The prompt template is stored at
`prompts/readiness_prompt.txt`.

The response must contain:

- `report`: a supportive report of at most 120 words.
- `learning_path`: exactly three objects with `step`, `skill`, and
  `resource_type`.

The app validates JSON, report length, step numbering, allowed skills,
resource types, and AI score conflicts. A score field that differs from the
Pandas score is rejected. The displayed score always remains the Pandas value.

## Installation

From the project directory in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

If PowerShell blocks activation, use:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Copy `.env.example` to `.env` and add a real key:

```text
GROQ_API_KEY=your_actual_key
GROQ_MODEL=openai/gpt-oss-20b
```

Never commit `.env`.

## Run in VS Code

1. Open the project folder in VS Code.
2. Open a new Terminal.
3. Activate `.venv` if it is not already active.
4. Run:

```powershell
python -m streamlit run app.py
```

Do not use the normal VS Code **Run Python File** button for this project.
Streamlit must launch the app through `python -m streamlit`.

The app opens at `http://localhost:8501`. Choose the included sample dataset or
upload a CSV.

## Testing

Run the automated test suite:

```powershell
python -m unittest discover -s tests -v
```

Actual result: 16 tests ran and passed.

Test coverage includes:

- Valid 60-record sample CSV
- Empty CSV
- Missing columns
- Duplicate IDs
- Invalid CGPA
- Invalid aptitude
- Invalid coding score
- Empty skills
- Unknown role
- Exact readiness formula
- Enrollment threshold at 49.99 and 50
- CSV download
- Groq API failure
- Groq timeout
- Invalid AI JSON
- AI score mismatch
- Valid AI JSON

The actual Streamlit entry point was also started with:

```powershell
python -m streamlit run app.py --server.headless true --server.port 8501
```

The server returned HTTP 200, the sample loaded with 60 students, metrics and
charts rendered, and the missing-key AI path displayed a clear error instead
of crashing.

See `test-log.md` for the test table and observed results.

## Prompt improvement and retest

The original prompt was embedded in `app.py` and the prompt file was unused.
It was improved by:

- Moving the prompt to `prompts/readiness_prompt.txt`.
- Using explicit facts placeholders.
- Stating the exact JSON schema and 120-word limit.
- Requiring exactly three allowed role skills.
- Adding independent score-conflict validation.

The improved prompt was retested by running the 16-test suite. All tests passed,
including valid JSON, malformed JSON, API failure, timeout, and score mismatch.
No pre-change test baseline was available, so no before/after pass-rate claim
is made.

## Responsible AI

- No names or gender are sent to Groq.
- Use synthetic or public, non-confidential student data.
- Missing skills come only from the uploaded skills and the fixed role list.
- Readiness calculations are deterministic and Pandas-only.
- AI output is validated before display.
- API credentials are read from environment variables or Streamlit Secrets.
- The app shows clear errors for missing keys, API failures, invalid JSON,
  timeouts, and conflicting score values.

## Project structure

```text
Placement-Readiness-Analyzer/
├── app.py
├── analyzer.py
├── groq_service.py
├── requirements.txt
├── README.md
├── .env.example
├── .gitignore
├── data/
│   └── student_skills.csv
├── prompts/
│   └── readiness_prompt.txt
├── tests/
│   └── test_app.py
└── test-log.md
```

## Repository and deployment

GitHub repository:

```text
https://github.com/your-username/placement-readiness-analyzer
```

Live deployment placeholder:

```text
https://your-live-app.streamlit.app
```

Replace both placeholders with the actual URLs after creating the repository
and deploying the app.
