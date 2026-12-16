import json
import os
import re
from pathlib import Path
from string import Template

from groq import APIError, APITimeoutError, Groq, GroqError
from streamlit.errors import StreamlitSecretNotFoundError


def get_groq_config(secrets=None):
    """Read Groq credentials from environment variables or secrets."""
    api_key = os.getenv("GROQ_API_KEY")
    model_name = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

    if secrets is not None:
        try:
            if not api_key:
                api_key = secrets.get("GROQ_API_KEY")
            if not os.getenv("GROQ_MODEL"):
                model_name = secrets.get("GROQ_MODEL", model_name)
        except StreamlitSecretNotFoundError:
            pass
    return api_key, model_name


def load_prompt_template(path):
    """Load the prompt template used for Groq requests."""
    return Path(path).read_text(encoding="utf-8")


def build_prompt(student, prompt_template):
    """Insert only the selected student's necessary facts into the template."""
    missing = [
        skill.strip()
        for skill in str(student["missing_skills"]).split(";")
        if skill.strip()
    ]
    role_skills = [
        skill
        for skill in student["allowed_role_skills"].split(";")
        if skill.strip()
    ]
    template = Template(prompt_template)
    return template.substitute(
        target_role=student["target_role"],
        cgpa=student["cgpa"],
        aptitude_score=student["aptitude_score"],
        coding_score=student["coding_score"],
        existing_skills=student["skills"] or "None",
        missing_skills=", ".join(missing) or "None",
        readiness_band=student["readiness_band"],
        readiness_score=student["readiness_score"],
        allowed_role_skills=", ".join(role_skills),
    )


def extract_json(text):
    """Extract a JSON object from raw text or a Markdown code fence."""
    cleaned = text.strip()
    cleaned = re.sub(
        r"^```(?:json)?\s*",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start < 0 or end < start:
        raise ValueError("The AI response did not contain a JSON object.")
    return json.loads(cleaned[start:end + 1])


def validate_ai_response(result, student):
    """Validate the AI schema and reject a conflicting readiness score."""
    if not isinstance(result, dict):
        raise ValueError("AI response must be a JSON object.")

    report = result.get("report")
    learning_path = result.get("learning_path")
    if not isinstance(report, str) or not report.strip():
        raise ValueError("AI report is missing or invalid.")
    if len(report.split()) > 120:
        raise ValueError("AI report exceeds the 120-word limit.")
    if not isinstance(learning_path, list) or len(learning_path) != 3:
        raise ValueError(
            "AI learning path must contain exactly three steps."
        )

    expected_score = round(float(student["readiness_score"]), 2)
    for score_field in ("score", "readiness_score"):
        if score_field in result:
            try:
                returned_score = round(float(result[score_field]), 2)
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    "AI returned an invalid readiness score."
                ) from exc
            if returned_score != expected_score:
                raise ValueError(
                    "AI returned a readiness score that conflicts with "
                    "the Pandas-calculated score."
                )

    allowed_skills = {
        skill.strip().casefold()
        for skill in student["allowed_role_skills"].split(";")
        if skill.strip()
    }
    validated_path = []
    for expected_step, item in enumerate(learning_path, start=1):
        if not isinstance(item, dict):
            raise ValueError("A learning-path item is not a JSON object.")
        skill = item.get("skill")
        resource_type = item.get("resource_type")
        if item.get("step") != expected_step:
            raise ValueError(
                "Learning steps must be numbered 1, 2, and 3."
            )
        if not isinstance(skill, str) or skill.casefold() not in allowed_skills:
            raise ValueError(
                "AI suggested a skill outside the target role's skill list."
            )
        if not isinstance(resource_type, str) or not resource_type.strip():
            raise ValueError(
                "A learning step is missing its resource_type."
            )
        validated_path.append(
            {
                "step": expected_step,
                "skill": skill,
                "resource_type": resource_type.strip(),
            }
        )

    return {
        "report": report.strip(),
        "learning_path": validated_path,
    }


def generate_ai_report(
    student,
    api_key,
    model_name,
    prompt_template,
    client=None,
    timeout=30,
):
    """Generate and validate a Groq report for one selected student."""
    if not api_key:
        return None, (
            "Groq API key is missing. Add GROQ_API_KEY to .env or "
            "Streamlit Secrets."
        )

    if client is None:
        client = Groq(api_key=api_key)

    student_with_role_skills = student.copy()
    role_skills = student_with_role_skills["allowed_role_skills"]
    if not role_skills:
        return None, "The selected target role is unsupported."

    prompt = build_prompt(student_with_role_skills, prompt_template)
    try:
        completion = client.chat.completions.create(
            model=model_name,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            response_format={"type": "json_object"},
            timeout=timeout,
        )
        result = extract_json(
            completion.choices[0].message.content or ""
        )
        return validate_ai_response(result, student_with_role_skills), None
    except APITimeoutError as exc:
        return None, f"Groq request timed out: {exc}"
    except APIError as exc:
        return None, f"Groq API error: {exc}"
    except GroqError as exc:
        return None, f"Groq SDK error: {exc}"
    except TimeoutError as exc:
        return None, f"Groq request timed out: {exc}"
    except (json.JSONDecodeError, ValueError, KeyError, IndexError, TypeError) as exc:
        return None, f"AI response could not be validated: {exc}"
