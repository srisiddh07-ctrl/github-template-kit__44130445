import pandas as pd


REQUIRED_COLUMNS = [
    "student_id",
    "branch",
    "cgpa",
    "aptitude_score",
    "coding_score",
    "skills",
    "target_role",
]

ROLE_SKILLS = {
    "Software Developer": ["Python", "Java", "SQL", "Git", "DSA"],
    "Data Analyst": ["Python", "SQL", "Excel", "Power BI", "Statistics"],
    "Web Developer": ["HTML", "CSS", "JavaScript", "React", "Git"],
    "Embedded Engineer": ["C", "C++", "Microcontrollers", "Embedded C", "UART"],
    "Mechanical Design Engineer": [
        "AutoCAD",
        "SolidWorks",
        "Engineering Drawing",
        "GD&T",
        "ANSYS",
    ],
}

WEIGHTS = {
    "CGPA": 0.20,
    "Aptitude": 0.30,
    "Coding": 0.30,
    "Skill match": 0.20,
}


def normalize_skill_list(value):
    """Convert a semicolon-separated skills cell into a normalized list."""
    if pd.isna(value):
        return []
    return [
        part.strip()
        for part in str(value).split(";")
        if part.strip()
    ]


def get_skill_match_and_gaps(row):
    """Return skill-match percentage, matched skills, and missing skills."""
    required = ROLE_SKILLS.get(str(row["target_role"]).strip())
    if required is None:
        return None, None, None

    student_skills = {
        skill.casefold()
        for skill in normalize_skill_list(row["skills"])
    }
    matched = [
        skill
        for skill in required
        if skill.casefold() in student_skills
    ]
    missing = [
        skill
        for skill in required
        if skill.casefold() not in student_skills
    ]
    match_pct = len(matched) / len(required) * 100
    return round(match_pct, 2), matched, missing


def calculate_readiness(row):
    """Calculate readiness using the fixed Pandas formula."""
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


def enrollment_status(score):
    """Return the enrollment status for the selected readiness rule."""
    if score < 50:
        return "Cannot be enrolled"
    return "Can be enrolled"


def validate_and_prepare(uploaded_df):
    """Validate a CSV DataFrame and add deterministic analysis columns."""
    errors = []
    missing_columns = [
        column
        for column in REQUIRED_COLUMNS
        if column not in uploaded_df.columns
    ]
    if missing_columns:
        return None, [
            "Missing required columns: " + ", ".join(missing_columns)
        ]
    if uploaded_df.empty:
        return None, ["The uploaded CSV has no student records."]

    df = uploaded_df.copy()
    df["student_id"] = df["student_id"].astype("string").str.strip()
    df["branch"] = df["branch"].astype("string").str.strip()
    df["target_role"] = df["target_role"].astype("string").str.strip()
    df["skills"] = df["skills"].fillna("").astype(str)

    for column in ["cgpa", "aptitude_score", "coding_score"]:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    if df["student_id"].isna().any() or df["student_id"].eq("").any():
        errors.append("Every row must have a student_id.")
    if df["student_id"].duplicated().any():
        errors.append("student_id values must be unique.")
    if df["branch"].isna().any() or df["branch"].eq("").any():
        errors.append("Branch cannot be empty.")
    if df["target_role"].isna().any() or df["target_role"].eq("").any():
        errors.append("target_role cannot be empty.")

    numeric_columns = ["cgpa", "aptitude_score", "coding_score"]
    if df[numeric_columns].isna().any().any():
        errors.append(
            "CGPA, aptitude_score, and coding_score must be valid numbers."
        )
    if not df["cgpa"].between(0, 10).all():
        errors.append("CGPA must be between 0 and 10.")
    if not df["aptitude_score"].between(0, 100).all():
        errors.append("aptitude_score must be between 0 and 100.")
    if not df["coding_score"].between(0, 100).all():
        errors.append("coding_score must be between 0 and 100.")

    valid_roles = df.loc[
        df["target_role"].notna() & df["target_role"].ne(""),
        "target_role",
    ]
    unknown_roles = sorted(set(valid_roles) - set(ROLE_SKILLS))
    if unknown_roles:
        errors.append(
            "Unsupported target role(s): "
            + ", ".join(unknown_roles)
            + ". Supported roles: "
            + ", ".join(ROLE_SKILLS)
        )

    if errors:
        return None, errors

    skill_results = df.apply(get_skill_match_and_gaps, axis=1)
    df["skill_match"] = [item[0] for item in skill_results]
    df["matched_skills"] = ["; ".join(item[1]) for item in skill_results]
    df["missing_skills"] = ["; ".join(item[2]) for item in skill_results]
    df["allowed_role_skills"] = df["target_role"].apply(
        lambda role: "; ".join(ROLE_SKILLS[role])
    )
    df["readiness_score"] = df.apply(calculate_readiness, axis=1)
    df["readiness_band"] = df["readiness_score"].apply(readiness_band)
    df["enrollment_status"] = df["readiness_score"].apply(enrollment_status)
    return df, []


def build_csv_download(df):
    """Return a UTF-8 CSV payload for Streamlit download."""
    return df.to_csv(index=False).encode("utf-8")
