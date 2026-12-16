import io
import json
import unittest
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
from groq import GroqError

from analyzer import (
    REQUIRED_COLUMNS,
    build_csv_download,
    calculate_readiness,
    enrollment_status,
    validate_and_prepare,
)
from groq_service import generate_ai_report, load_prompt_template


ROOT = Path(__file__).resolve().parents[1]


def valid_row(student_id="STU001"):
    return {
        "student_id": student_id,
        "branch": "CSE",
        "cgpa": 8.0,
        "aptitude_score": 70,
        "coding_score": 80,
        "skills": "Python;Java;SQL;Git;DSA",
        "target_role": "Software Developer",
    }


def prepared_student():
    prepared, errors = validate_and_prepare(pd.DataFrame([valid_row()]))
    if errors:
        raise AssertionError(errors)
    return prepared.iloc[0]


class FakeCompletions:
    def __init__(self, content=None, error=None):
        self.content = content
        self.error = error

    def create(self, **_kwargs):
        if self.error:
            raise self.error
        message = SimpleNamespace(content=self.content)
        choice = SimpleNamespace(message=message)
        return SimpleNamespace(choices=[choice])


class FakeClient:
    def __init__(self, content=None, error=None):
        completions = FakeCompletions(content=content, error=error)
        self.chat = SimpleNamespace(completions=completions)


class AnalyzerTests(unittest.TestCase):
    def test_valid_sample_csv(self):
        source = pd.read_csv(ROOT / "data" / "student_skills.csv")
        prepared, errors = validate_and_prepare(source)
        self.assertEqual(errors, [])
        self.assertEqual(len(prepared), 60)
        self.assertIn("readiness_score", prepared.columns)

    def test_empty_csv(self):
        source = pd.DataFrame(columns=REQUIRED_COLUMNS)
        _, errors = validate_and_prepare(source)
        self.assertTrue(any("no student records" in error for error in errors))

    def test_missing_columns(self):
        source = pd.DataFrame([valid_row()])
        source = source.drop(columns=["coding_score"])
        _, errors = validate_and_prepare(source)
        self.assertTrue(any("coding_score" in error for error in errors))

    def test_duplicate_student_ids(self):
        source = pd.DataFrame([valid_row(), valid_row()])
        _, errors = validate_and_prepare(source)
        self.assertTrue(any("unique" in error for error in errors))

    def test_invalid_cgpa(self):
        row = valid_row()
        row["cgpa"] = 11
        _, errors = validate_and_prepare(pd.DataFrame([row]))
        self.assertTrue(any("CGPA" in error for error in errors))

    def test_invalid_aptitude_score(self):
        row = valid_row()
        row["aptitude_score"] = 101
        _, errors = validate_and_prepare(pd.DataFrame([row]))
        self.assertTrue(any("aptitude_score" in error for error in errors))

    def test_invalid_coding_score(self):
        row = valid_row()
        row["coding_score"] = -1
        _, errors = validate_and_prepare(pd.DataFrame([row]))
        self.assertTrue(any("coding_score" in error for error in errors))

    def test_empty_skills(self):
        row = valid_row()
        row["skills"] = ""
        prepared, errors = validate_and_prepare(pd.DataFrame([row]))
        self.assertEqual(errors, [])
        self.assertEqual(
            prepared.iloc[0]["missing_skills"],
            "Python; Java; SQL; Git; DSA",
        )

    def test_unknown_target_role(self):
        row = valid_row()
        row["target_role"] = "Unknown Role"
        _, errors = validate_and_prepare(pd.DataFrame([row]))
        self.assertTrue(any("Unsupported target role" in error for error in errors))

    def test_exact_readiness_formula(self):
        row = valid_row()
        self.assertEqual(calculate_readiness(row), 81.0)

    def test_cannot_be_enrolled_below_50(self):
        self.assertEqual(enrollment_status(49.99), "Cannot be enrolled")

    def test_can_be_enrolled_at_50(self):
        self.assertEqual(enrollment_status(50), "Can be enrolled")

    def test_csv_download(self):
        prepared, errors = validate_and_prepare(pd.DataFrame([valid_row()]))
        self.assertEqual(errors, [])
        downloaded = pd.read_csv(io.BytesIO(build_csv_download(prepared)))
        self.assertEqual(downloaded.iloc[0]["student_id"], "STU001")
        self.assertIn("readiness_score", downloaded.columns)


class GroqServiceTests(unittest.TestCase):
    def setUp(self):
        self.student = prepared_student()
        self.template = load_prompt_template(
            ROOT / "prompts" / "readiness_prompt.txt"
        )

    def test_groq_api_failure(self):
        client = FakeClient(error=GroqError("service unavailable"))
        _, error = generate_ai_report(
            self.student,
            api_key="test-key",
            model_name="test-model",
            prompt_template=self.template,
            client=client,
        )
        self.assertIn("Groq SDK error", error)

    def test_groq_timeout(self):
        client = FakeClient(error=TimeoutError("request timed out"))
        _, error = generate_ai_report(
            self.student,
            api_key="test-key",
            model_name="test-model",
            prompt_template=self.template,
            client=client,
        )
        self.assertIn("timed out", error)

    def test_invalid_ai_json(self):
        client = FakeClient(content="{invalid")
        _, error = generate_ai_report(
            self.student,
            api_key="test-key",
            model_name="test-model",
            prompt_template=self.template,
            client=client,
        )
        self.assertIn("could not be validated", error)

    def test_ai_score_mismatch(self):
        response = {
            "report": "A concise and encouraging readiness report.",
            "learning_path": [
                {"step": 1, "skill": "Python", "resource_type": "Course"},
                {"step": 2, "skill": "Java", "resource_type": "Practice"},
                {"step": 3, "skill": "SQL", "resource_type": "Docs"},
            ],
            "score": 0,
        }
        client = FakeClient(content=json.dumps(response))
        _, error = generate_ai_report(
            self.student,
            api_key="test-key",
            model_name="test-model",
            prompt_template=self.template,
            client=client,
        )
        self.assertIn("conflicts with", error)

    def test_valid_ai_json(self):
        response = {
            "report": "You have a strong foundation and a clear path forward.",
            "learning_path": [
                {"step": 1, "skill": "Python", "resource_type": "Course"},
                {"step": 2, "skill": "Java", "resource_type": "Practice"},
                {"step": 3, "skill": "SQL", "resource_type": "Docs"},
            ],
        }
        client = FakeClient(content=json.dumps(response))
        result, error = generate_ai_report(
            self.student,
            api_key="test-key",
            model_name="test-model",
            prompt_template=self.template,
            client=client,
        )
        self.assertIsNone(error)
        self.assertEqual(len(result["learning_path"]), 3)


if __name__ == "__main__":
    unittest.main()
