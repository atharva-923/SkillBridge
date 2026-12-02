import json
import os
import unittest
from unittest.mock import patch

from insights_service import (
    InsightsUnavailableError,
    InsightsValidationError,
    default_completer,
    evaluate_practice_answer,
    explore_plan,
    recommend_next_focus,
)
from report_parser import parse_career_report
from tests.test_report_parser import SAMPLE_REPORT


class TestInsightsService(unittest.TestCase):
    def setUp(self):
        self.plan = parse_career_report(SAMPLE_REPORT, slug="priya_sharma")
        self.plan["progress"] = {
            "completed_topics": [],
            "completed_milestones": [],
            "completed_checklist": [],
            "acquired_gaps": [],
        }

    def test_explore_plan_validates_query_and_parses_structured_response(self):
        with self.assertRaises(InsightsValidationError):
            explore_plan(self.plan, " ")

        def stub_completer(sys_p, usr_p):
            self.assertIn("Priya Sharma", usr_p)
            self.assertIn("FastAPI", usr_p)
            return json.dumps({
                "answer": "Start with Phase 1 focusing on HTTP fundamentals and FastAPI routing.",
                "key_points": ["Complete REST API design topics", "Build the CRUD milestone"],
                "related_sections": [
                    {"tab": "roadmap", "label": "Phase 1: Foundations & Prerequisites"},
                    {"tab": "invalid_tab", "label": "Overview"},
                ],
                "follow_up_topics": ["PostgreSQL indexing"],
            })

        res = explore_plan(self.plan, "What should I learn first?", completer=stub_completer)
        self.assertIn("Phase 1", res["answer"])
        self.assertEqual(len(res["key_points"]), 2)
        self.assertEqual(res["related_sections"][0]["tab"], "roadmap")
        self.assertEqual(res["related_sections"][1]["tab"], "overview")

    def test_explore_plan_strips_technical_terms_and_handles_bad_json(self):
        def noisy_completer(_s, _u):
            return "```json\n{\"answer\": \"Ask Gemini or Groq about Phase 1.\", \"key_points\": [], \"related_sections\": [], \"follow_up_topics\": []}\n```"

        res = explore_plan(self.plan, "Phase 1 summary", completer=noisy_completer)
        self.assertNotIn("Gemini", res["answer"])
        self.assertNotIn("Groq", res["answer"])

        def broken_completer(_s, _u):
            return "not json at all"

        with self.assertRaises(InsightsUnavailableError):
            explore_plan(self.plan, "Phase 1 summary", completer=broken_completer)

    def test_recommend_next_focus(self):
        def stub_completer(_s, usr_p):
            self.assertIn("[todo] Topic:", usr_p)
            return json.dumps({
                "summary": "You are ready to begin Phase 1 backend foundations.",
                "priority_next_steps": [
                    {
                        "title": "Master HTTP and REST conventions",
                        "reason": "Forms the foundation for your FastAPI project.",
                        "target_tab": "roadmap",
                    }
                ],
                "suggested_project_focus": "Start designing the Task Queue Service schema.",
            })

        res = recommend_next_focus(self.plan, completer=stub_completer)
        self.assertEqual(len(res["priority_next_steps"]), 1)
        self.assertEqual(res["priority_next_steps"][0]["target_tab"], "roadmap")

    def test_evaluate_practice_answer_validation_and_feedback(self):
        with self.assertRaises(InsightsValidationError):
            evaluate_practice_answer(self.plan, "q_1", "too short")

        with self.assertRaises(InsightsValidationError):
            evaluate_practice_answer(
                self.plan, "q_999", "This is a long enough answer for validation."
            )

        def stub_completer(_s, usr_p):
            self.assertIn("database indexes", usr_p)
            return json.dumps({
                "verdict": "Strong",
                "strengths": ["Correctly explained avoiding full table scans."],
                "missing_points": ["Mention write amplification on inserts/updates."],
                "refined_example": "Indexes use sorted B-Tree structures for fast lookups while adding minor write overhead.",
            })

        res = evaluate_practice_answer(
            self.plan,
            "q_1",
            "Indexes use B-Tree structures so the database avoids scanning every row.",
            completer=stub_completer,
        )
        self.assertEqual(res["verdict"], "Strong")
        self.assertEqual(len(res["strengths"]), 1)
        self.assertEqual(len(res["missing_points"]), 1)

    def test_default_completer_falls_back_to_alternate_provider(self):
        with (
            patch("insights_service.load_dotenv"),
            patch.dict(
                os.environ,
                {
                    "LLM_PROVIDER": "groq",
                    "GROQ_API_KEY": "gsk_test_expired",
                    "GEMINI_API_KEY": "AIza_test_valid",
                },
                clear=False,
            ),
            patch("insights_service._call_groq", side_effect=RuntimeError("401 expired")),
            patch("insights_service._call_gemini", return_value="OK") as mock_gemini,
        ):
            out = default_completer("sys", "usr")
            self.assertEqual(out, "OK")
            mock_gemini.assert_called_once_with("sys", "usr")


if __name__ == "__main__":
    unittest.main()
