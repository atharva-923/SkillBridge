import tempfile
import unittest
from pathlib import Path

from planner_service import (
    get_plan_progress,
    list_saved_plans,
    load_plan,
    slugify_name,
    update_plan_progress,
)
from tests.test_report_parser import SAMPLE_REPORT


class TestPlannerService(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base_dir = Path(self.tmp.name)
        (self.base_dir / "career_plan_priya_sharma.md").write_text(
            SAMPLE_REPORT, encoding="utf-8"
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_slugify_name(self):
        self.assertEqual(slugify_name("Atharva Patil"), "atharva_patil")
        self.assertEqual(slugify_name("  Jane-Doe! "), "jane_doe")
        self.assertEqual(slugify_name("   "), "candidate")

    def test_list_and_load_saved_plans(self):
        plans = list_saved_plans(self.base_dir)
        self.assertEqual(len(plans), 1)
        self.assertEqual(plans[0]["slug"], "priya_sharma")
        self.assertEqual(plans[0]["name"], "Priya Sharma")
        self.assertEqual(plans[0]["readiness_level"], "Transitioning")
        self.assertEqual(plans[0]["completion_pct"], 0)

        loaded = load_plan("priya_sharma", self.base_dir)
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded["profile"]["target_domain"], "Backend Engineer")
        self.assertNotIn("Active LLM Provider", loaded["markdown"])

    def test_progress_persistence_updates_completion(self):
        loaded = load_plan("priya_sharma", self.base_dir)
        topic_id = loaded["roadmap"]["phases"][0]["topics"][0]["id"]
        chk_id = loaded["interview"]["checklist"][0]["id"]

        updated = update_plan_progress(
            "priya_sharma",
            {"completed_topics": [topic_id], "completed_checklist": [chk_id]},
            base_dir=self.base_dir,
        )
        self.assertEqual(updated["completed_topics"], [topic_id])
        self.assertEqual(get_plan_progress("priya_sharma", self.base_dir)["completed_checklist"], [chk_id])

        plans = list_saved_plans(self.base_dir)
        # 2 topics + 1 checklist = 3 trackable items; 2 completed -> 67%
        self.assertEqual(plans[0]["completion_pct"], 67)

    def test_load_missing_or_unsafe_slug_returns_none(self):
        self.assertIsNone(load_plan("nonexistent", self.base_dir))
        self.assertIsNone(load_plan("../secret", self.base_dir))


if __name__ == "__main__":
    unittest.main()
