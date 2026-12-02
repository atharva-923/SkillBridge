import json
import tempfile
import unittest
from pathlib import Path

import httpx

from app import create_app
from tests.test_report_parser import SAMPLE_REPORT


class TestSkillBridgeAPI(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base_dir = Path(self.tmp.name)
        (self.base_dir / "career_plan_priya_sharma.md").write_text(
            SAMPLE_REPORT, encoding="utf-8"
        )

        def stub_completer(sys_prompt, _user_prompt):
            if "explore" in sys_prompt.lower():
                return json.dumps({
                    "answer": "Start with Phase 1 focusing on HTTP fundamentals and FastAPI.",
                    "key_points": ["Complete FastAPI routing", "Build the CRUD service"],
                    "related_sections": [{"tab": "roadmap", "label": "Phase 1"}],
                    "follow_up_topics": ["PostgreSQL indexing"],
                })
            if "next steps" in sys_prompt.lower() or "progression advisor" in sys_prompt.lower():
                return json.dumps({
                    "summary": "You are ready to begin Phase 1 topics.",
                    "priority_next_steps": [
                        {
                            "title": "Build FastAPI CRUD service",
                            "reason": "Covers your core backend gap.",
                            "target_tab": "roadmap",
                        }
                    ],
                    "suggested_project_focus": "Start Task Queue Service.",
                })
            return json.dumps({
                "verdict": "Strong",
                "strengths": ["Clear explanation of B-Tree lookups."],
                "missing_points": ["Mention insert/update write cost."],
                "refined_example": "Indexes speed up reads via B-Tree lookups with slight write overhead.",
            })

        self.app = create_app(base_dir=self.base_dir, completer=stub_completer)
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.app),
            base_url="http://testserver",
        )

    async def asyncTearDown(self):
        await self.client.aclose()
        self.tmp.cleanup()

    async def test_list_get_and_export_plan(self):
        res = await self.client.get("/api/plans")
        self.assertEqual(res.status_code, 200)
        plans = res.json()["plans"]
        self.assertEqual(len(plans), 1)
        self.assertEqual(plans[0]["slug"], "priya_sharma")

        detail = await self.client.get("/api/plans/priya_sharma")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["plan"]["profile"]["name"], "Priya Sharma")

        missing = await self.client.get("/api/plans/does_not_exist")
        self.assertEqual(missing.status_code, 404)

        exported = await self.client.get("/api/plans/priya_sharma/export")
        self.assertEqual(exported.status_code, 200)
        self.assertNotIn("Active LLM Provider", exported.text)

    async def test_update_progress_endpoint(self):
        detail = (await self.client.get("/api/plans/priya_sharma")).json()["plan"]
        topic_id = detail["roadmap"]["phases"][0]["topics"][0]["id"]

        res = await self.client.put(
            "/api/plans/priya_sharma/progress",
            json={"completed_topics": [topic_id]},
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["progress"]["completed_topics"], [topic_id])

    async def test_explore_focus_and_evaluate_endpoints(self):
        bad_explore = await self.client.post(
            "/api/plans/priya_sharma/explore", json={"query": ""}
        )
        self.assertEqual(bad_explore.status_code, 400)

        explore = await self.client.post(
            "/api/plans/priya_sharma/explore",
            json={"query": "Where should I start?"},
        )
        self.assertEqual(explore.status_code, 200)
        self.assertIn("Phase 1", explore.json()["result"]["answer"])

        focus = await self.client.post("/api/plans/priya_sharma/focus")
        self.assertEqual(focus.status_code, 200)
        self.assertEqual(len(focus.json()["result"]["priority_next_steps"]), 1)

        bad_eval = await self.client.post(
            "/api/plans/priya_sharma/evaluate-answer",
            json={"question_id": "q_1", "answer": "short"},
        )
        self.assertEqual(bad_eval.status_code, 400)

        eval_res = await self.client.post(
            "/api/plans/priya_sharma/evaluate-answer",
            json={
                "question_id": "q_1",
                "answer": "Database indexes use B-Tree structures to locate rows without scanning the whole table.",
            },
        )
        self.assertEqual(eval_res.status_code, 200)
        self.assertEqual(eval_res.json()["result"]["verdict"], "Strong")

    async def test_generate_plan_validation(self):
        res = await self.client.post(
            "/api/plans/generate",
            json={
                "name": "",
                "education": "B.Tech",
                "current_skills": "Python",
                "target_domain": "Backend",
            },
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn("error", res.json())

    async def test_serves_ui_without_ai_or_tech_jargon(self):
        root = await self.client.get("/")
        self.assertEqual(root.status_code, 200)
        self.assertIn("SkillBridge", root.text)

        frontend_src = Path(__file__).resolve().parent.parent / "frontend" / "src"
        if frontend_src.exists():
            combined = "\n".join(
                p.read_text(encoding="utf-8")
                for p in frontend_src.rglob("*")
                if p.is_file() and p.suffix in {".js", ".jsx", ".css", ".html"}
            ).lower()
            forbidden = [
                "ai assistant",
                "ai chat",
                "ask ai",
                "powered by",
                "ai-generated",
                "chatgpt",
                "crewai",
                "groq",
                "gemini",
                "llm",
                "starlette",
                "github",
            ]
            for term in forbidden:
                self.assertNotIn(term, combined, f"Unexpected UI term found: {term}")


if __name__ == "__main__":
    unittest.main()
