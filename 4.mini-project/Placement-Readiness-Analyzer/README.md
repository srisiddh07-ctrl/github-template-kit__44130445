# Placement Readiness Analyzer

A Streamlit application that evaluates student placement readiness from a CSV file, identifies skill gaps for supported job roles, and uses the Groq API to generate a short readiness report and a three-step learning path.

## Features

- Upload and validate a student CSV file.
- Preview uploaded student records.
- Calculate readiness scores using Pandas.
- Compare student skills with role-specific skill requirements.
- Filter students by branch and readiness band.
- Display a leaderboard and individual student analysis.
- Generate an AI report (maximum 120 words) and exactly three learning steps.
- Export the batch summary as CSV.
- Includes a synthetic sample dataset with 60 students.

## Technology

- Python
- Streamlit
- Pandas
- Groq API
- python-dotenv

## Dataset

File: `data/student_skills.csv`

Required columns:
`student_id, branch, cgpa, aptitude_score, coding_score, skills, target_role`

`skills` must be semicolon-separated. This repository uses synthetic sample data, not real student records.

Supported roles and skill lists are defined in `app.py`:
- Software Developer: Python, Java, SQL, Git, DSA
- Data Analyst: Python, SQL, Excel, Power BI, Statistics
- Web Developer: HTML, CSS, JavaScript, React, Git
- Embedded Engineer: C, C++, Microcontrollers, Embedded C, UART
- Mechanical Design Engineer: AutoCAD, SolidWorks, Engineering Drawing, GD&T, ANSYS

Unknown roles are rejected with a clear validation message. Add a role and its required skills to `ROLE_SKILLS` before using it.

## Readiness score formula

The PDF specifies that Pandas must calculate the score, but it does not prescribe weights. This project uses the following proposed fixed weights:

- CGPA: 20% (CGPA is first converted from a 10-point scale to a 100-point scale)
- Aptitude: 30%
- Coding: 30%
- Skill match: 20%

`Skill match = matched required skills / total required role skills × 100`

`Readiness = (CGPA × 10 × 0.20) + (Aptitude × 0.30) + (Coding × 0.30) + (Skill match × 0.20)`

Readiness bands:
- Ready: 75–100
- Nearly: 50–74.99
- Not yet: below 50

These weights and thresholds are project design choices, not values supplied by the assignment PDF.

## Setup (Windows PowerShell)

1. Install Python 3.10+ and VS Code.
2. Open this folder in VS Code.
3. Create and activate a virtual environment:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

4. Install dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

5. Copy `.env.example` to `.env` and add your Groq API key:

   ```text
   GROQ_API_KEY=your_actual_key
   GROQ_MODEL=llama-3.3-70b-versatile
   ```

   Use a model currently available to your Groq account. Never commit `.env`.

6. Start the app:

   ```powershell
   streamlit run app.py
   ```

7. In the browser, choose **Load included sample dataset** or upload `data/student_skills.csv`.

## Groq API and deployment secrets

The app reads `GROQ_API_KEY` and optionally `GROQ_MODEL` from environment variables or Streamlit Secrets. For Streamlit Community Cloud, add these under the app's Secrets settings:

```toml
GROQ_API_KEY = "your_actual_key"
GROQ_MODEL = "llama-3.3-70b-versatile"
```

Do not put a real key in source code, GitHub, screenshots, or shared documents. If no key is configured, CSV analysis and scoring still work; the AI report button displays a clear error.

## AI workflow and prompt

The application sends only the selected student's relevant fields, computed category, computed score for context, missing skills, and allowed role skills to Groq. It does not send the full CSV.

The prompt is also saved in `prompts/readiness_prompt.txt`. The model must return JSON containing:
- `report`: up to 120 words.
- `learning_path`: exactly three objects with `step`, `skill`, and `resource_type`.

The app validates the response and rejects malformed JSON, a report over 120 words, incorrect step numbering, or skills outside the selected role's skill list. The score is never read from AI output; the displayed score remains the Pandas-computed value.

## Testing

See `test-log.md`. Run the test checklist with the sample file and additional edge-case CSVs. Record actual PASS/FAIL outcomes before submission.

## Responsible AI

- Suggestions are based on role skills and student skill data, not name or gender.
- Use synthetic or public, non-confidential data.
- The AI does not calculate or change scores.
- The application validates role skills and AI response structure.
- Do not upload real personal or confidential student data.

## Deployment

Deploy the repository through [Streamlit Community Cloud](https://share.streamlit.io/), set `app.py` as the main file, and configure the API key under app Secrets. Add the live app URL here after deployment.

## Repository contents

- `app.py` — Streamlit application
- `requirements.txt` — Python dependencies
- `data/student_skills.csv` — 60 synthetic student records
- `prompts/readiness_prompt.txt` — AI prompt
- `.env.example` — environment variable template without secrets
- `test-log.md` — test checklist and result log
