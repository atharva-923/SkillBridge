"""
planner_service.py - Core career plan management, progress persistence,
and pipeline orchestration wrapping the existing CrewAI agents and tasks.
"""

from __future__ import annotations

import json
import os
import re
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from report_parser import parse_career_report, sanitize_markdown_for_export


BASE_DIR = Path(__file__).resolve().parent
PROGRESS_FILENAME = "plan_progress.json"

STAGE_LABELS = [
    ("analyzing_skills", "Analyzing current skills and role requirements"),
    ("building_roadmap", "Structuring phased learning roadmap"),
    ("designing_projects", "Designing portfolio project blueprints"),
    ("preparing_interview", "Compiling interview readiness strategy"),
    ("saving", "Finalizing your career plan"),
]


def slugify_name(name: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", name.strip().lower()).strip("_")
    return cleaned or "candidate"


def _progress_file(base_dir: Path) -> Path:
    return base_dir / PROGRESS_FILENAME


def _read_all_progress(base_dir: Path) -> dict[str, Any]:
    path = _progress_file(base_dir)
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def _write_all_progress(base_dir: Path, data: dict[str, Any]) -> None:
    path = _progress_file(base_dir)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def get_plan_progress(slug: str, base_dir: Path = BASE_DIR) -> dict[str, list[str]]:
    all_progress = _read_all_progress(base_dir)
    entry = all_progress.get(slug, {})
    return {
        "completed_topics": list(entry.get("completed_topics", [])),
        "completed_milestones": list(entry.get("completed_milestones", [])),
        "completed_checklist": list(entry.get("completed_checklist", [])),
        "acquired_gaps": list(entry.get("acquired_gaps", [])),
    }


def update_plan_progress(
    slug: str,
    updates: dict[str, list[str]],
    base_dir: Path = BASE_DIR,
) -> dict[str, list[str]]:
    all_progress = _read_all_progress(base_dir)
    current = get_plan_progress(slug, base_dir)
    for key in (
        "completed_topics",
        "completed_milestones",
        "completed_checklist",
        "acquired_gaps",
    ):
        if key in updates and isinstance(updates[key], list):
            current[key] = [str(item) for item in updates[key]]
    all_progress[slug] = current
    _write_all_progress(base_dir, all_progress)
    return current


def list_saved_plans(base_dir: Path = BASE_DIR) -> list[dict[str, Any]]:
    plans: list[dict[str, Any]] = []
    for md_path in sorted(
        base_dir.glob("career_plan_*.md"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    ):
        slug = md_path.stem[len("career_plan_") :]
        try:
            content = md_path.read_text(encoding="utf-8")
        except OSError:
            continue
        parsed = parse_career_report(content, slug=slug)
        profile = parsed["profile"]
        progress = get_plan_progress(slug, base_dir)

        total_topics = sum(len(p["topics"]) for p in parsed["roadmap"]["phases"])
        total_checklist = len(parsed["interview"]["checklist"])
        total_trackable = total_topics + total_checklist
        completed_count = len(
            set(progress["completed_topics"])
        ) + len(set(progress["completed_checklist"]))
        completion_pct = (
            round((completed_count / total_trackable) * 100)
            if total_trackable > 0
            else 0
        )

        plans.append({
            "slug": slug,
            "name": profile["name"] or slug.replace("_", " ").title(),
            "education": profile["education"],
            "target_domain": profile["target_domain"],
            "generated_on": profile["generated_on"],
            "readiness_level": parsed["skill_analysis"]["readiness"]["level"],
            "skills_count": len(profile["current_skills"]),
            "gaps_count": len(parsed["skill_analysis"]["gaps"]),
            "projects_count": len(parsed["projects"]["projects"]),
            "completion_pct": completion_pct,
        })
    return plans


def load_plan(slug: str, base_dir: Path = BASE_DIR) -> dict[str, Any] | None:
    safe_slug = re.sub(r"[^a-zA-Z0-9_-]", "", slug)
    if not safe_slug:
        return None
    md_path = base_dir / f"career_plan_{safe_slug}.md"
    if not md_path.exists():
        return None
    raw_md = md_path.read_text(encoding="utf-8")
    parsed = parse_career_report(raw_md, slug=safe_slug)
    parsed["progress"] = get_plan_progress(safe_slug, base_dir)
    parsed["markdown"] = sanitize_markdown_for_export(raw_md)
    return parsed


def format_report_markdown(
    inputs: dict[str, str],
    full_report_body: str,
    generated_at: datetime | None = None,
) -> str:
    timestamp = (generated_at or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")
    return f"""# SkillBridge Career Progression Plan

| Profile Attribute | Details |
|---|---|
| **Candidate Name** | {inputs['name']} |
| **Education / Degree** | {inputs['education']} |
| **Current Skills** | {inputs['current_skills']} |
| **Target Career Domain** | {inputs['target_domain']} |
| **Generated On** | {timestamp} |

---

{full_report_body}
"""


def run_career_pipeline(
    name: str,
    education: str,
    current_skills: str,
    target_domain: str,
    base_dir: Path = BASE_DIR,
    on_stage: Callable[[str, str], None] | None = None,
) -> dict[str, Any]:
    """Executes the 4-stage sequential CrewAI career planning pipeline and saves the report."""
    inputs = {
        "name": name.strip(),
        "education": education.strip(),
        "current_skills": current_skills.strip(),
        "target_domain": target_domain.strip(),
    }

    if on_stage:
        on_stage("analyzing_skills", "Analyzing current skills and role requirements")

    os.environ.setdefault("CREWAI_TELEMETRY_OPT_OUT", "true")
    os.environ.setdefault("OTEL_SDK_DISABLED", "true")
    os.environ.setdefault("CREWAI_TRACING_ENABLED", "false")

    from crewai import Crew, Process
    from agents import (
        VERBOSE,
        create_interview_coach_agent,
        create_projects_mentor_agent,
        create_roadmap_generator_agent,
        create_skill_analyzer_agent,
        get_llm,
    )
    from tasks import (
        create_interview_strategy_task,
        create_projects_task,
        create_roadmap_task,
        create_skill_analysis_task,
    )

    llm = get_llm()
    skill_analyzer = create_skill_analyzer_agent(llm=llm)
    roadmap_generator = create_roadmap_generator_agent(llm=llm)
    projects_mentor = create_projects_mentor_agent(llm=llm)
    interview_coach = create_interview_coach_agent(llm=llm)

    task_skill_analysis = create_skill_analysis_task(skill_analyzer)
    task_roadmap = create_roadmap_task(roadmap_generator, context_tasks=[task_skill_analysis])
    task_projects = create_projects_task(
        projects_mentor, context_tasks=[task_skill_analysis, task_roadmap]
    )
    task_interview = create_interview_strategy_task(
        interview_coach,
        context_tasks=[task_skill_analysis, task_roadmap, task_projects],
    )

    stage_by_index = {
        0: ("building_roadmap", "Structuring phased learning roadmap"),
        1: ("designing_projects", "Designing portfolio project blueprints"),
        2: ("preparing_interview", "Compiling interview readiness strategy"),
        3: ("saving", "Finalizing your career plan"),
    }
    completed_tasks = {"count": 0}

    def _task_callback(_output: Any) -> None:
        idx = completed_tasks["count"]
        completed_tasks["count"] += 1
        if on_stage and idx in stage_by_index:
            stage_code, stage_label = stage_by_index[idx]
            on_stage(stage_code, stage_label)

    crew = Crew(
        agents=[
            skill_analyzer,
            roadmap_generator,
            projects_mentor,
            interview_coach,
        ],
        tasks=[
            task_skill_analysis,
            task_roadmap,
            task_projects,
            task_interview,
        ],
        process=Process.sequential,
        verbose=VERBOSE,
        task_callback=_task_callback,
    )

    result = crew.kickoff(inputs=inputs)

    section_headers = [
        "1. Skill & Gap Analysis",
        "2. Phased Learning Roadmap",
        "3. Hands-on Portfolio Projects & Learning Path",
        "4. Interview Preparation Strategy & 30-Day Plan",
    ]
    combined_sections = []
    if hasattr(result, "tasks_output") and result.tasks_output:
        for idx, task_out in enumerate(result.tasks_output):
            title = (
                section_headers[idx]
                if idx < len(section_headers)
                else f"Section {idx + 1}"
            )
            raw_text = task_out.raw if hasattr(task_out, "raw") else str(task_out)
            combined_sections.append(f"## {title}\n\n{raw_text}")
        full_report_body = "\n\n---\n\n".join(combined_sections)
    else:
        full_report_body = str(result)

    slug = slugify_name(inputs["name"])
    output_path = base_dir / f"career_plan_{slug}.md"
    report_content = format_report_markdown(inputs, full_report_body)
    output_path.write_text(report_content, encoding="utf-8")

    return load_plan(slug, base_dir=base_dir) or {
        "slug": slug,
        "markdown": report_content,
    }


class PlanJobManager:
    """Manages asynchronous career plan generation jobs for the web workspace."""

    def __init__(self, base_dir: Path = BASE_DIR) -> None:
        self.base_dir = base_dir
        self._lock = threading.Lock()
        self._jobs: dict[str, dict[str, Any]] = {}

    def start_job(
        self,
        name: str,
        education: str,
        current_skills: str,
        target_domain: str,
    ) -> dict[str, Any]:
        job_id = uuid.uuid4().hex[:12]
        job = {
            "job_id": job_id,
            "status": "running",
            "stage": "analyzing_skills",
            "stage_label": "Analyzing current skills and role requirements",
            "slug": slugify_name(name),
            "error": "",
        }
        with self._lock:
            self._jobs[job_id] = job

        def _update_stage(stage: str, label: str) -> None:
            with self._lock:
                if job_id in self._jobs:
                    self._jobs[job_id]["stage"] = stage
                    self._jobs[job_id]["stage_label"] = label

        def _worker() -> None:
            try:
                plan = run_career_pipeline(
                    name=name,
                    education=education,
                    current_skills=current_skills,
                    target_domain=target_domain,
                    base_dir=self.base_dir,
                    on_stage=_update_stage,
                )
                with self._lock:
                    self._jobs[job_id]["status"] = "completed"
                    self._jobs[job_id]["stage"] = "completed"
                    self._jobs[job_id]["stage_label"] = "Career plan ready"
                    self._jobs[job_id]["slug"] = plan.get("slug", job["slug"])
            except Exception:
                with self._lock:
                    self._jobs[job_id]["status"] = "failed"
                    self._jobs[job_id]["stage"] = "failed"
                    self._jobs[job_id]["error"] = (
                        "We couldn't complete your career plan right now. "
                        "Please verify your details and configuration, then try again."
                    )

        thread = threading.Thread(target=_worker, daemon=True)
        thread.start()
        return dict(job)

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            job = self._jobs.get(job_id)
            return dict(job) if job else None
