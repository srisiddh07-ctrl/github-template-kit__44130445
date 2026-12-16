import os
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from analyzer import (
    REQUIRED_COLUMNS,
    ROLE_SKILLS,
    WEIGHTS,
    build_csv_download,
    validate_and_prepare,
)
from groq_service import (
    generate_ai_report,
    get_groq_config,
    load_prompt_template,
)


load_dotenv()

st.set_page_config(
    page_title="Placement Readiness Analyzer",
    page_icon="🎓",
    layout="wide",
)

st.markdown(
    """
    <style>
    [data-testid="stMetric"] {
        background: #ffffff;
        border: 1px solid #dbeafe;
        border-radius: 12px;
        padding: 16px;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.06);
    }
    [data-testid="stMetricLabel"] { color: #334155; }
    [data-testid="stMetricValue"] { color: #1d4ed8; }
    </style>
    """,
    unsafe_allow_html=True,
)


def get_api_config():
    """Read API configuration from environment variables or Streamlit Secrets."""
    return get_groq_config(st.secrets)


def render_metrics(df):
    total = len(df)
    average = df["readiness_score"].mean()
    ready_count = int((df["readiness_band"] == "Ready").sum())
    nearly_count = int((df["readiness_band"] == "Nearly").sum())
    not_yet_count = int((df["readiness_band"] == "Not yet").sum())

    columns = st.columns(5)
    columns[0].metric("Total students", total)
    columns[1].metric("Average readiness", f"{average:.1f}%")
    columns[2].metric("Ready", ready_count)
    columns[3].metric("Nearly ready", nearly_count)
    columns[4].metric("Not yet ready", not_yet_count)


def render_average_scores(df):
    st.markdown("#### Average student scores")
    columns = st.columns(4)
    columns[0].metric("Average CGPA", f"{df['cgpa'].mean():.2f} / 10")
    columns[1].metric(
        "Average aptitude",
        f"{df['aptitude_score'].mean():.1f} / 100",
    )
    columns[2].metric(
        "Average coding",
        f"{df['coding_score'].mean():.1f} / 100",
    )
    columns[3].metric(
        "Average skill match",
        f"{df['skill_match'].mean():.1f}%",
    )


def render_branch_analysis(df):
    st.subheader("Branch-wise analysis")
    branch_summary = (
        df.groupby("branch", as_index=False)
        .agg(
            total_students=("student_id", "count"),
            average_readiness=("readiness_score", "mean"),
            ready_students=("readiness_band", lambda values: (values == "Ready").sum()),
        )
        .sort_values("average_readiness", ascending=False)
    )
    branch_summary["average_readiness"] = branch_summary["average_readiness"].round(2)
    st.dataframe(branch_summary, use_container_width=True, hide_index=True)
    st.bar_chart(
        branch_summary.set_index("branch")[["average_readiness"]],
        color="#2563eb",
    )


def render_individual_report(filtered_df):
    st.subheader("Individual student report")
    if filtered_df.empty:
        st.warning("No students match the selected filters.")
        return

    selected_id = st.selectbox(
        "Choose a student",
        filtered_df["student_id"].tolist(),
    )
    student = filtered_df.loc[filtered_df["student_id"] == selected_id].iloc[0]

    st.markdown("#### Student profile")
    profile = st.columns(3)
    profile[0].write(f"**Student ID:** {student['student_id']}")
    profile[1].write(f"**Branch:** {student['branch']}")
    profile[2].write(f"**Target role:** {student['target_role']}")

    scores = st.columns(5)
    scores[0].metric("CGPA", f"{student['cgpa']:.2f} / 10")
    scores[1].metric("Aptitude", f"{student['aptitude_score']:.1f} / 100")
    scores[2].metric("Coding", f"{student['coding_score']:.1f} / 100")
    scores[3].metric("Readiness", f"{student['readiness_score']:.2f} / 100")
    scores[4].metric("Category", student["readiness_band"])

    if student["enrollment_status"] == "Cannot be enrolled":
        st.error(f"Enrollment status: {student['enrollment_status']}")
    else:
        st.success(f"Enrollment status: {student['enrollment_status']}")

    st.write(f"**Existing skills:** {student['skills'] or 'No skills listed'}")
    st.write(f"**Matched skills:** {student['matched_skills'] or 'None'}")
    st.write(
        "**Courses to study (missing skills):** "
        f"{student['missing_skills'] or 'No missing courses'}"
    )

    if st.button("Generate AI readiness report", type="primary"):
        api_key, model_name = get_api_config()
        if not api_key:
            st.error(
                "Groq API key is missing. Add GROQ_API_KEY to .env or "
                "Streamlit Secrets."
            )
            return

        prompt_path = Path(__file__).parent / "prompts" / "readiness_prompt.txt"
        try:
            prompt_template = load_prompt_template(prompt_path)
        except OSError as exc:
            st.error(f"Could not load the AI prompt template: {exc}")
            return

        with st.spinner("Generating report with Groq..."):
            result, error = generate_ai_report(
                student,
                api_key=api_key,
                model_name=model_name,
                prompt_template=prompt_template,
            )
        if error:
            st.error(error)
        else:
            st.success(
                "AI report generated. The displayed readiness score remains "
                "the Pandas-computed score."
            )
            st.markdown("#### Readiness report")
            st.write(result["report"])
            st.markdown("#### Three-step learning path")
            for item in result["learning_path"]:
                st.write(
                    f"**Step {item['step']}: {item['skill']}** — "
                    f"{item['resource_type']}"
                )


st.title("Placement Readiness Analyzer")
st.caption(
    "Evaluate placement readiness, identify skill gaps, and build a practical "
    "learning path."
)
st.info(
    "Readiness scores are calculated with Pandas. Groq AI only explains the "
    "Pandas result and suggests learning activities."
)

with st.sidebar:
    st.header("About")
    st.write(
        "A CSV-based placement analytics tool with AI-assisted guidance."
    )
    st.subheader("Supported roles")
    for role in ROLE_SKILLS:
        st.write(f"- {role}")
    st.caption(
        "Weights: CGPA 20%, Aptitude 30%, Coding 30%, Skill match 20%."
    )

sample_path = Path(__file__).parent / "data" / "student_skills.csv"
uploaded_file = st.file_uploader(
    "Upload a student CSV",
    type=["csv"],
    help="Required columns: " + ", ".join(REQUIRED_COLUMNS),
)

source_df = None
if uploaded_file is not None:
    try:
        source_df = pd.read_csv(uploaded_file)
    except (OSError, UnicodeError, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
        st.error(f"Could not read the CSV file: {exc}")
else:
    st.info("Upload your CSV file to begin, or load the included sample dataset.")
    if st.button("Load included sample dataset"):
        st.session_state["use_sample"] = True
    if st.session_state.get("use_sample", False):
        try:
            source_df = pd.read_csv(sample_path)
        except (OSError, UnicodeError, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
            st.error(f"Could not read the sample dataset: {exc}")

if source_df is not None:
    prepared_df, validation_errors = validate_and_prepare(source_df)
    if validation_errors:
        for error in validation_errors:
            st.error(error)
    else:
        df = prepared_df

        with st.expander("Preview uploaded student data", expanded=False):
            st.dataframe(df[REQUIRED_COLUMNS], use_container_width=True)

        st.subheader("Placement overview")
        render_metrics(df)
        render_average_scores(df)

        st.markdown("#### Readiness distribution")
        distribution = df["readiness_band"].value_counts().reindex(
            ["Ready", "Nearly", "Not yet"],
            fill_value=0,
        )
        st.bar_chart(distribution, color="#2563eb")

        render_branch_analysis(df)

        st.subheader("Filter students")
        filter_columns = st.columns(2)
        branches = ["All"] + sorted(df["branch"].unique().tolist())
        bands = ["All", "Ready", "Nearly", "Not yet"]
        selected_branch = filter_columns[0].selectbox("Branch", branches)
        selected_band = filter_columns[1].selectbox("Readiness band", bands)

        filtered_df = df.copy()
        if selected_branch != "All":
            filtered_df = filtered_df[filtered_df["branch"] == selected_branch]
        if selected_band != "All":
            filtered_df = filtered_df[
                filtered_df["readiness_band"] == selected_band
            ]

        st.subheader("Student leaderboard")
        display_columns = [
            "student_id",
            "branch",
            "target_role",
            "readiness_score",
            "readiness_band",
            "skill_match",
            "enrollment_status",
        ]
        leaderboard = filtered_df.sort_values(
            "readiness_score",
            ascending=False,
        )
        st.dataframe(
            leaderboard[display_columns],
            use_container_width=True,
            hide_index=True,
        )

        st.download_button(
            "Download batch summary CSV",
            data=build_csv_download(leaderboard),
            file_name="placement_readiness_summary.csv",
            mime="text/csv",
        )

        render_individual_report(filtered_df)

        st.caption(
            "Pandas calculates every score, count, average, filter, and export. "
            "Groq is used only for explanatory text and learning suggestions."
        )

st.divider()
st.caption("Placement Readiness Analyzer | Generative AI Mini Project")
