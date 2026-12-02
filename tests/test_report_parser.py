import unittest
from pathlib import Path

from report_parser import parse_career_report, sanitize_markdown_for_export


SAMPLE_REPORT = """# AI Career Mentor: Comprehensive Career Strategy & Skill Analysis

| Profile Attribute | Details |
|---|---|
| **Candidate Name** | Priya Sharma |
| **Education / Degree** | B.E. in Information Technology |
| **Current Skills** | Python, SQL, Git |
| **Target Career Domain** | Backend Engineer |
| **Generated On** | 2026-11-15 10:00:00 |
| **Active LLM Provider** | GROQ |

---

## 1. Skill & Gap Analysis

### Current Strengths
- **Python** – Core scripting and problem-solving proficiency.
- **SQL** – Relational queries and schema basics.

### Critical Skill Gaps
- **REST APIs & FastAPI** – Designing production HTTP services.
- **Docker** – Containerizing backend workloads.

### Readiness Level
**Transitioning** – Strong fundamentals in Python and SQL; needs framework and deployment experience.

### Priority Focus Areas
1. **FastAPI & Pydantic** – Build typed REST services.
2. **PostgreSQL Indexing** – Optimize query latency.

---

## 2. Phased Learning Roadmap

## Phase 1: Foundations & Prerequisites (4 weeks)

**Key Topics**
- HTTP fundamentals and REST design
- FastAPI routing and validation

**Recommended Free/Open Resources**
- FastAPI Docs – https://fastapi.tiangolo.com/
- PostgreSQL Tutorial – https://www.postgresqltutorial.com/

**Measurable Milestone**
- Build and test a CRUD service with validation.

---

## 3. Hands-on Portfolio Projects & Learning Path

## Project 1: Task Queue Service
**Problem Statement**
Build a reliable background job processor with status tracking.

**Tech Stack**
- Backend: Python, FastAPI, PostgreSQL
- Ops: Docker, GitHub Actions

**Architectural Components & Implementation Steps**
1. Design job schema and status transitions.
2. Expose REST endpoints for job submission and polling.

**Resume Bullet Points**
- Engineered a task queue API handling 500+ concurrent jobs with PostgreSQL persistence.
- Automated container builds and integration tests using Docker and CI pipelines.

---

## 4. Interview Preparation Strategy & 30‑Day Plan

## Top Technical Interview Questions

| # | Question | Core Concept | Expected Technical Answer |
|---|---|---|---|
| 1 | **How do database indexes improve read speed?** | B-Tree indexing | Indexes create sorted lookup structures that avoid full table scans at the cost of extra write overhead. |

## Practical System Design / Scenario Question

**Scenario:**
Design a URL shortener supporting high read traffic.

**Architecture Approach**
1. Use base62 encoding with a relational store.
2. Cache hot redirects in Redis.

## Behavioral / Project Storytelling (STAR)

**Situation** – Slow report generation endpoint timed out for large exports.
**Task** – Cut latency under 2 seconds.
**Action** –
1. Added composite database indexes.
2. Moved CSV export to an async worker.
**Result** – Reduced p95 latency by 78%.

## 30‑Day Preparation Checklist

| Week | Focus | Tasks |
|---|---|---|
| **1** | API Foundations | • Build 3 endpoints<br>• Add schema validation |
"""


class TestReportParser(unittest.TestCase):
    def test_parses_structured_sections_and_strips_provider(self):
        parsed = parse_career_report(SAMPLE_REPORT, slug="priya_sharma")
        profile = parsed["profile"]

        self.assertEqual(profile["name"], "Priya Sharma")
        self.assertEqual(profile["education"], "B.E. in Information Technology")
        self.assertEqual(profile["current_skills"], ["Python", "SQL", "Git"])
        self.assertEqual(profile["target_domain"], "Backend Engineer")
        self.assertNotIn("provider", profile)

        analysis = parsed["skill_analysis"]
        self.assertEqual(len(analysis["strengths"]), 2)
        self.assertEqual(analysis["strengths"][0]["title"], "Python")
        self.assertEqual(len(analysis["gaps"]), 2)
        self.assertEqual(analysis["readiness"]["level"], "Transitioning")
        self.assertEqual(len(analysis["priorities"]), 2)

        phases = parsed["roadmap"]["phases"]
        self.assertEqual(len(phases), 1)
        self.assertEqual(phases[0]["duration"], "4 weeks")
        self.assertEqual(len(phases[0]["topics"]), 2)
        self.assertEqual(phases[0]["resources"][0]["url"], "https://fastapi.tiangolo.com/")
        self.assertEqual(len(phases[0]["milestones"]), 1)

        projects = parsed["projects"]["projects"]
        self.assertEqual(len(projects), 1)
        self.assertEqual(projects[0]["title"], "Task Queue Service")
        self.assertEqual(len(projects[0]["resume_bullets"]), 2)

        interview = parsed["interview"]
        self.assertEqual(len(interview["questions"]), 1)
        self.assertIn("B-Tree", interview["questions"][0]["concept"])
        self.assertIn("URL shortener", interview["system_design"]["scenario"])
        self.assertIn("Slow report", interview["star_story"]["situation"])
        self.assertEqual(len(interview["checklist"]), 1)
        self.assertEqual(interview["checklist"][0]["tasks"], ["Build 3 endpoints", "Add schema validation"])

    def test_sanitize_markdown_removes_ai_branding(self):
        sanitized = sanitize_markdown_for_export(SAMPLE_REPORT)
        self.assertNotIn("Active LLM Provider", sanitized)
        self.assertNotIn("AI Career Mentor", sanitized)
        self.assertIn("# SkillBridge Career Progression Plan", sanitized)

    def test_parses_existing_local_report_if_present(self):
        local_report = Path(__file__).resolve().parent.parent / "career_plan_atharva_patil.md"
        if not local_report.exists():
            self.skipTest("No local career_plan_atharva_patil.md present")
        parsed = parse_career_report(local_report.read_text(encoding="utf-8"), slug="atharva_patil")
        self.assertEqual(parsed["profile"]["name"], "Atharva Patil")
        self.assertEqual(len(parsed["roadmap"]["phases"]), 3)
        self.assertEqual(len(parsed["projects"]["projects"]), 3)
        self.assertEqual(len(parsed["interview"]["questions"]), 6)
        self.assertEqual(len(parsed["interview"]["checklist"]), 10)


if __name__ == "__main__":
    unittest.main()
