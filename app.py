import json
import os
import re
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from groq import Groq

# -------------------- App configuration --------------------
st.set_page_config(
    page_title="Placement Readiness Analyzer",
    page_icon="🎓",
    layout="wide",
)

load_dotenv()

REQUIRED_COLUMNS = [
    "student_id", "branch", "cgpa", "aptitude_score",
    "coding_score", "skills", "target_role"
]

ROLE_SKILLS = {
    "Software Developer": ["Python", "Java", "SQL", "Git", "DSA"],
    "Data Analyst": ["Python", "SQL", "Excel", "Power BI", "Statistics"],
    "Web Developer": ["HTML", "CSS", "JavaScript", "React", "Git"],
    "Embedded Engineer": ["C", "C++", "Microcontrollers", "Embedded C", "UART"],
    "Mechanical Design Engineer": ["AutoCAD", "SolidWorks", "Engineering Drawing", "GD&T", "ANSYS"],
}

WEIGHTS = {
    "CGPA": 0.20,
    "Aptitude": 0.30,
    "Coding": 0.30,
    "Skill match": 0.20,
}

st.title("🎓 Placement Readiness Analyzer")
st.caption("Evaluate placement readiness, identify skill gaps, and build a practical learning path.")
st.info(
    "Readiness scores are calculated by the application's Pandas logic. "
    "Groq AI only explains the result and suggests learning activities."
)

# -------------------- Core calculations --------------------
def normalize_skill_list(value):
    """Convert a semicolon-separated skills cell into a normalized list."""
    if pd.isna(value):
        return []
    return [part.strip() for part in str(value).split(";") if part.strip()]


def get_skill_match_and_gaps(row):
    required = ROLE_SKILLS.get(str(row["target_role"]).strip())
    if required is None:
        return None, None, None

    student_skills = {skill.casefold() for skill in normalize_skill_list(row["skills"])}
    matched = [skill for skill in required if skill.casefold() in student_skills]
    missing = [skill for skill in required if skill.casefold() not in student_skills]
    match_pct = (len(matched) / len(required) * 100) if required else 0.0
    return round(match_pct, 2), matched, missing


def calculate_readiness(row):
    skill_match, _, _ = get_skill_match_and_gaps(row)
    if skill_match is None:
        return None
    score = (
        float(row["cgpa"]) * 10 * WEIGHTS["CGPA"]
        + float(row["aptitude_score"]) * WEIGHTS["Aptitude"]
        + float(row["coding_score"]) * WEIGHTS["Coding"]
        + skill_match * WEIGHTS["Skill match"]
    )
    return round(score, 2)


def readiness_band(score):
    if score >= 75:
        return "Ready"
    if score >= 50:
        return "Nearly"
    return "Not yet"


def validate_and_prepare(uploaded_df):
    errors = []
    missing_columns = [c for c in REQUIRED_COLUMNS if c not in uploaded_df.columns]
    if missing_columns:
        return None, [f"Missing required columns: {', '.join(missing_columns)}"]
    if uploaded_df.empty:
        return None, ["The uploaded CSV has no student records."]

    df = uploaded_df.copy()
    df["student_id"] = df["student_id"].astype("string").str.strip()
    df["branch"] = df["branch"].astype("string").str.strip()
    df["target_role"] = df["target_role"].astype("string").str.strip()
    df["skills"] = df["skills"].fillna("").astype(str)

    for col in ["cgpa", "aptitude_score", "coding_score"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    if df["student_id"].isna().any() or (df["student_id"] == "").any():
        errors.append("Every row must have a student_id.")
    if df["student_id"].duplicated().any():
        errors.append("student_id values must be unique.")
    if df[["branch", "target_role"]].isna().any().any():
        errors.append("Branch and target_role cannot be empty.")
    if df[["cgpa", "aptitude_score", "coding_score"]].isna().any().any():
        errors.append("CGPA, aptitude_score, and coding_score must be valid numbers.")
    if not df["cgpa"].between(0, 10).all():
        errors.append("CGPA must be between 0 and 10.")
    if not df["aptitude_score"].between(0, 100).all():
        errors.append("aptitude_score must be between 0 and 100.")
    if not df["coding_score"].between(0, 100).all():
        errors.append("coding_score must be between 0 and 100.")

    unknown_roles = sorted(set(df["target_role"]) - set(ROLE_SKILLS))
    if unknown_roles:
        errors.append(
            "Unsupported target role(s): "
            + ", ".join(unknown_roles)
            + ". Supported roles: "
            + ", ".join(ROLE_SKILLS)
        )

    if errors:
        return None, errors

    if len(df) < 50:
        st.warning(f"The PDF requires at least 50 records. This file has {len(df)}.")

    skill_results = df.apply(get_skill_match_and_gaps, axis=1)
    df["skill_match"] = [item[0] for item in skill_results]
    df["matched_skills"] = ["; ".join(item[1]) for item in skill_results]
    df["missing_skills"] = ["; ".join(item[2]) for item in skill_results]
    df["readiness_score"] = df.apply(calculate_readiness, axis=1)
    df["readiness_band"] = df["readiness_score"].apply(readiness_band)
    return df, []


# -------------------- Groq integration --------------------
def get_groq_client():
    api_key = os.getenv("GROQ_API_KEY")
    model_name = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    try:
        if not api_key:
            api_key = st.secrets.get("GROQ_API_KEY")
        if not os.getenv("GROQ_MODEL"):
            model_name = st.secrets.get("GROQ_MODEL", model_name)
    except Exception:
        pass
    if not api_key:
        return None, model_name
    return Groq(api_key=api_key), model_name


def extract_json(text):
    """Accept a JSON object, including one wrapped in a Markdown code fence."""
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end < start:
        raise ValueError("The AI response did not contain a JSON object.")
    return json.loads(cleaned[start:end + 1])


def generate_ai_report(student):
    client, model_name = get_groq_client()
    if client is None:
        return None, "Groq API key is missing. Add GROQ_API_KEY to .env or Streamlit Secrets."

    missing = [s for s in str(student["missing_skills"]).split(";") if s.strip()]
    role_skills = ROLE_SKILLS[str(student["target_role"])]
    prompt = f"""
You are a supportive campus placement mentor.
Use only the supplied facts. Do not use student name, gender, or personal identity.
Do not calculate or change any score. Do not mention a numeric readiness score or percentage.
Write an encouraging report of no more than 120 words.
Suggest exactly three learning steps in valid JSON.

Student facts:
Target role: {student['target_role']}
CGPA: {student['cgpa']} / 10
Aptitude score: {student['aptitude_score']} / 100
Coding score: {student['coding_score']} / 100
Existing skills: {student['skills']}
Missing role skills: {missing}
Pandas-computed readiness category: {student['readiness_band']}
Pandas-computed readiness score (for context only; never repeat or alter it): {student['readiness_score']}
Allowed role skills: {role_skills}

Return ONLY this JSON structure:
{{
  "report": "A concise supportive report, at most 120 words.",
  "learning_path": [
    {{"step": 1, "skill": "one allowed role skill", "resource_type": "Course / documentation / practice exercises"}},
    {{"step": 2, "skill": "one allowed role skill", "resource_type": "Course / documentation / practice exercises"}},
    {{"step": 3, "skill": "one allowed role skill", "resource_type": "Course / documentation / practice exercises"}}
  ]
}}
Choose missing skills first. If fewer than three skills are missing, use other allowed role skills for strengthening.
Do not add a score field.
"""
    try:
        completion = client.chat.completions.create(
            model=model_name,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            response_format={"type": "json_object"},
        )
        result = extract_json(completion.choices[0].message.content or "")
        report = result.get("report")
        path = result.get("learning_path")

        if not isinstance(report, str) or not report.strip():
            raise ValueError("AI report is missing or invalid.")
        if len(report.split()) > 120:
            raise ValueError("AI report exceeds the 120-word limit.")
        if not isinstance(path, list) or len(path) != 3:
            raise ValueError("AI learning path must contain exactly three steps.")

        allowed = {skill.casefold() for skill in role_skills}
        validated_path = []
        for expected_step, item in enumerate(path, start=1):
            if not isinstance(item, dict):
                raise ValueError("A learning-path item is not a JSON object.")
            skill = item.get("skill")
            resource_type = item.get("resource_type")
            if item.get("step") != expected_step:
                raise ValueError("Learning steps must be numbered 1, 2, and 3.")
            if not isinstance(skill, str) or skill.casefold() not in allowed:
                raise ValueError("AI suggested a skill outside the target role's skill list.")
            if not isinstance(resource_type, str) or not resource_type.strip():
                raise ValueError("A learning step is missing its resource_type.")
            validated_path.append({
                "step": expected_step,
                "skill": skill,
                "resource_type": resource_type.strip(),
            })

        # The score is deliberately not accepted from the model. It remains the Pandas value.
        return {"report": report.strip(), "learning_path": validated_path}, None
    except Exception as exc:
        return None, f"AI report could not be validated or generated: {exc}"


# -------------------- User interface --------------------
with st.sidebar:
    st.header("About this project")
    st.write("A CSV-based placement analytics tool with AI-assisted guidance.")
    st.subheader("Supported target roles")
    for role in ROLE_SKILLS:
        st.write(f"• {role}")
    st.caption("Score weights: CGPA 20%, Aptitude 30%, Coding 30%, Skill match 20%.")

sample_path = Path(__file__).parent / "data" / "student_skills.csv"
uploaded_file = st.file_uploader("Upload student_skills.csv", type=["csv"])

if uploaded_file is None:
    st.info("Upload your CSV file to begin, or try the included sample dataset.")
    if st.button("Load included sample dataset"):
        st.session_state["use_sample"] = True
    use_sample = st.session_state.get("use_sample", False)
    if use_sample and sample_path.exists():
        source_df = pd.read_csv(sample_path)
    else:
        source_df = None
else:
    source_df = None
    try:
        source_df = pd.read_csv(uploaded_file)
    except Exception as exc:
        st.error(f"Could not read the CSV file: {exc}")

if source_df is not None:
    prepared, validation_errors = validate_and_prepare(source_df)
    if validation_errors:
        for error in validation_errors:
            st.error(error)
    elif prepared is not None:
        df = prepared

        with st.expander("Preview uploaded student data", expanded=False):
            st.dataframe(df[REQUIRED_COLUMNS], use_container_width=True)

        st.subheader("Placement overview")
        total = len(df)
        average = df["readiness_score"].mean()
        ready_count = int((df["readiness_band"] == "Ready").sum())
        nearly_count = int((df["readiness_band"] == "Nearly").sum())
        not_yet_count = int((df["readiness_band"] == "Not yet").sum())

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total students", total)
        c2.metric("Average readiness", f"{average:.1f}%")
        c3.metric("Ready", ready_count)
        c4.metric("Nearly / Not yet", f"{nearly_count} / {not_yet_count}")

        chart_data = df["readiness_band"].value_counts().reindex(
            ["Ready", "Nearly", "Not yet"], fill_value=0
        )
        st.bar_chart(chart_data)

        st.subheader("Filter students")
        f1, f2 = st.columns(2)
        branches = ["All"] + sorted(df["branch"].dropna().unique().tolist())
        bands = ["All", "Ready", "Nearly", "Not yet"]
        selected_branch = f1.selectbox("Branch", branches)
        selected_band = f2.selectbox("Readiness band", bands)

        filtered = df.copy()
        if selected_branch != "All":
            filtered = filtered[filtered["branch"] == selected_branch]
        if selected_band != "All":
            filtered = filtered[filtered["readiness_band"] == selected_band]

        st.subheader("Student leaderboard")
        display_columns = [
            "student_id", "branch", "target_role", "readiness_score",
            "readiness_band", "skill_match"
        ]
        leaderboard = filtered.sort_values("readiness_score", ascending=False)
        st.dataframe(
            leaderboard[display_columns],
            use_container_width=True,
            hide_index=True,
        )

        export_df = leaderboard.copy()
        csv_bytes = export_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            "⬇️ Download batch summary CSV",
            data=csv_bytes,
            file_name="placement_readiness_summary.csv",
            mime="text/csv",
        )

        st.subheader("Individual student report")
        if filtered.empty:
            st.warning("No students match the selected filters.")
        else:
            selected_id = st.selectbox(
                "Choose a student",
                filtered["student_id"].tolist(),
            )
            student = filtered.loc[filtered["student_id"] == selected_id].iloc[0]

            a, b, c = st.columns(3)
            a.metric("Readiness score", f"{student['readiness_score']:.2f} / 100")
            b.metric("Readiness band", student["readiness_band"])
            c.metric("Skill match", f"{student['skill_match']:.1f}%")

            st.write(f"**Target role:** {student['target_role']}")
            st.write(f"**Existing skills:** {student['skills'] or 'No skills listed'}")
            st.write(f"**Matched skills:** {student['matched_skills'] or 'None'}")
            st.write(f"**Missing skills:** {student['missing_skills'] or 'None'}")

            if st.button("✨ Generate AI readiness report", type="primary"):
                with st.spinner("Generating report with Groq..."):
                    result, error = generate_ai_report(student)
                if error:
                    st.error(error)
                else:
                    st.success("AI report generated. The displayed score remains the Pandas-computed score.")
                    st.markdown("#### Readiness report")
                    st.write(result["report"])
                    st.markdown("#### Three-step learning path")
                    for item in result["learning_path"]:
                        st.write(
                            f"**Step {item['step']}: {item['skill']}** — "
                            f"{item['resource_type']}"
                        )

        st.caption(
            "Method: Pandas calculates every score, count, average, filter, and export. "
            "Groq is used only for explanatory text and learning suggestions."
        )

st.divider()
st.caption("Placement Readiness Analyzer | Generative AI Mini Project AI-02")
