import json
import os
import re
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from groq import Groq

BASE = Path(__file__).parent
COLS = ["student_id", "branch", "cgpa", "aptitude_score", "coding_score", "skills", "target_role"]
NUMS = {"cgpa": 10, "aptitude_score": 100, "coding_score": 100}
ROLES = {
    "Software Developer": ["Python", "Java", "SQL", "Git", "DSA"],
    "Data Analyst": ["Python", "SQL", "Excel", "Power BI", "Statistics"],
    "Web Developer": ["HTML", "CSS", "JavaScript", "React", "Git"],
    "Embedded Engineer": ["C", "C++", "Microcontrollers", "Embedded C", "UART"],
    "Mechanical Design Engineer": ["AutoCAD", "SolidWorks", "Engineering Drawing", "GD&T", "ANSYS"],
}


def analyze(df):
    """Scores and skill gaps, computed only with pandas/Python."""
    missing_cols = [c for c in COLS if c not in df.columns]
    if missing_cols:
        raise ValueError(f"Missing columns: {', '.join(missing_cols)}")
    if df.empty:
        raise ValueError("The CSV has no student rows.")
    df = df.copy()
    for col, top in NUMS.items():
        df[col] = pd.to_numeric(df[col], errors="coerce")
        if not df[col].between(0, top).all():
            raise ValueError(f"{col} must be a number from 0 to {top} in every row.")
    df["skills"] = df["skills"].fillna("").astype(str)
    df["target_role"] = df["target_role"].fillna("").astype(str).str.strip()
    if df["student_id"].isna().any() or df["student_id"].duplicated().any():
        raise ValueError("student_id must be filled in and unique.")

    def gaps(row):
        have = {s.strip().lower() for s in row["skills"].split(";")}
        return [s for s in ROLES.get(row["target_role"], []) if s.lower() not in have]

    df["missing_skills"] = df.apply(lambda r: "; ".join(gaps(r)), axis=1)
    known = df["target_role"].isin(ROLES)
    match = df.apply(lambda r: 100 * (1 - len(gaps(r)) / len(ROLES[r["target_role"]]))
                     if r["target_role"] in ROLES else None, axis=1).astype(float)
    df["score"] = (df["cgpa"] * 10 * 0.2 + df["aptitude_score"] * 0.3
                   + df["coding_score"] * 0.3 + match * 0.2).round(2)
    df["band"] = pd.cut(df["score"], [-1, 49.999, 74.999, 100],
                        labels=["Not yet", "Nearly", "Ready"]).astype(object)
    df.loc[~known, "band"] = "Unknown role"
    return df


def check(out, student):
    """Return the AI output if valid, else raise ValueError."""
    score = float(student["score"])
    report, path = out.get("report"), out.get("learning_path")
    if not isinstance(report, str) or not 0 < len(report.split()) <= 120:
        raise ValueError("report must be 1-120 words")
    if float(out.get("score", -1)) != score:
        raise ValueError("score was changed")
    if any(float(n) != score for n in re.findall(r"\d+(?:\.\d+)?", report)):
        raise ValueError("report contains a different number")
    if not isinstance(path, list) or [p.get("step") for p in path] != [1, 2, 3]:
        raise ValueError("learning_path must have steps 1, 2, 3")
    skills = [p.get("skill") for p in path]
    missing = [s for s in student["missing_skills"].split("; ") if s]
    if not set(skills) <= set(ROLES[student["target_role"]]) or len(set(skills)) != 3:
        raise ValueError("need 3 different skills from the role list")
    if len(set(skills) & set(missing)) != min(3, len(missing)):
        raise ValueError("missing skills must come first")
    if not all(str(p.get("resource_type", "")).strip() for p in path):
        raise ValueError("resource_type is empty")
    return out


def ai_report(student, key):
    prompt = (BASE / "prompts" / "report_prompt.txt").read_text(encoding="utf-8")
    # Only the fields the prompt needs: no ID, name, gender or full CSV.
    facts = {k: student[k] for k in ["target_role", "skills", "missing_skills", "band"]}
    facts["score"] = float(student["score"])
    facts["role_skills"] = ROLES[student["target_role"]]
    client = Groq(api_key=key, timeout=30)
    error = ""
    for _ in range(3):  # regenerate invalid output
        res = client.chat.completions.create(
            model="openai/gpt-oss-20b",
            messages=[{"role": "system", "content": prompt},
                      {"role": "user", "content": json.dumps(facts)}],
            response_format={"type": "json_object"},
            temperature=0.2,
        )
        try:
            return check(json.loads(res.choices[0].message.content), student)
        except (ValueError, TypeError, AttributeError) as e:
            error = str(e)
    raise ValueError(f"AI output stayed invalid after 3 tries: {error}")


def api_key():
    load_dotenv(BASE / ".env", override=True)
    if os.getenv("GROQ_API_KEY"):
        return os.getenv("GROQ_API_KEY").strip()
    try:
        return st.secrets["GROQ_API_KEY"]
    except Exception:
        return None


def main():
    st.title("Placement Readiness Analyzer")
    file = st.file_uploader("Upload student_skills.csv", type="csv")
    if not file:
        return
    try:
        raw = pd.read_csv(file)
        df = analyze(raw)
    except Exception as e:
        st.error(f"Cannot use this file: {e}")
        return
    st.subheader("Preview")
    st.dataframe(raw)

    branches = st.multiselect("Branch", sorted(df["branch"].dropna().unique()))
    bands = st.multiselect("Readiness band", sorted(df["band"].unique()))
    view = df
    if branches:
        view = view[view["branch"].isin(branches)]
    if bands:
        view = view[view["band"].isin(bands)]
    if view.empty:
        st.warning("No students match these filters.")
        return

    st.subheader("Leaderboard")
    board = view.sort_values("score", ascending=False)
    st.dataframe(board, hide_index=True)
    st.download_button("Export summary CSV", board.to_csv(index=False), "summary.csv")

    st.subheader("Individual report")
    sid = st.selectbox("Student", board["student_id"])
    s = board[board["student_id"] == sid].iloc[0]
    if s["band"] == "Unknown role":
        st.warning(f"Unknown target role '{s['target_role']}'. Supported: {', '.join(ROLES)}")
        return
    st.metric("Readiness score", f"{s['score']:.2f}", s["band"], delta_color="off")
    st.write("**Missing skills:**", s["missing_skills"] or "None")
    if st.button("Generate AI report"):
        key = api_key()
        if not key:
            st.error("GROQ_API_KEY is not set (.env or Streamlit Secrets).")
            return
        try:
            with st.spinner("Writing report..."):
                out = ai_report(s, key)
            st.write(out["report"])
            st.json(out["learning_path"])
        except Exception as e:
            st.error(f"Could not generate the report: {e}")


if __name__ == "__main__":
    main()