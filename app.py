"""
app.py - SkillBridge web application server.
Serves the React career progression workspace and backend endpoints for
plan management, progress tracking, CrewAI pipeline execution,
natural-language plan exploration, next-focus insights, and practice feedback.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from dotenv import load_dotenv
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles


BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"
PROGRESS_FILENAME = "plan_progress.json"

CompleterFn = Callable[[str, str], str]
ALLOWED_TABS = {"overview", "roadmap", "projects", "interview"}

_DASH_TRANSLATION = str.maketrans({
    "\u2010": "-",
    "\u2011": "-",
    "\u2012": "-",
    "\u2013": "-",
    "\u2014": "-",
    "\u00a0": " ",
    "\u202f": " ",
})

_TECHNICAL_TERM_RE = re.compile(
    r"\b(?:groq|gemini|openai|llama|llm|crewai|langchain|chatgpt|gpt-\d)\b",
    re.IGNORECASE,
)


class InsightsValidationError(ValueError):
    """Raised when user input is missing or invalid."""


class InsightsUnavailableError(RuntimeError):
    """Raised when the insight engine cannot fulfill a request."""


# ---------------------------------------------------------------------------
# Report Parsing & Sanitization
# ---------------------------------------------------------------------------


def _normalize_text(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n").translate(_DASH_TRANSLATION)


def _clean_md_inline(text: str) -> str:
    text = text.strip()
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"__(.+?)__", r"\1", text)
    text = re.sub(r"`(.+?)`", r"\1", text)
    return text.strip()


def _split_item_title_desc(raw: str) -> dict[str, str]:
    cleaned = raw.strip()
    match = re.match(r"^\*\*(.+?)\*\*\s*(?:[-–—:]\s*)?(.*)$", cleaned)
    if match:
        return {
            "title": _clean_md_inline(match.group(1)),
            "description": _clean_md_inline(match.group(2)),
        }
    colon_match = re.match(r"^([^:]{2,60}):\s+(.+)$", _clean_md_inline(cleaned))
    if colon_match:
        return {
            "title": colon_match.group(1).strip(),
            "description": colon_match.group(2).strip(),
        }
    return {"title": _clean_md_inline(cleaned), "description": ""}


def _make_id(prefix: str, text: str) -> str:
    digest = hashlib.sha1(text.encode("utf-8")).hexdigest()[:10]
    return f"{prefix}_{digest}"


def _parse_bullet_lines(block: str) -> list[str]:
    items: list[str] = []
    for line in block.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        m = re.match(r"^(?:[-*•]|\d+[.)])\s+(.*)$", stripped)
        if m:
            items.append(m.group(1).strip())
        elif items and not stripped.startswith("#"):
            items[-1] = f"{items[-1]} {stripped}"
    return items


def _parse_profile_table(header_block: str) -> dict[str, Any]:
    profile: dict[str, Any] = {
        "name": "",
        "education": "",
        "current_skills": [],
        "current_skills_raw": "",
        "target_domain": "",
        "generated_on": "",
    }
    for line in header_block.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2:
            continue
        key = _clean_md_inline(cells[0]).lower()
        val = cells[1].strip()
        if not key or key.startswith("-") or key == "profile attribute":
            continue
        if "candidate name" in key or key == "name":
            profile["name"] = val
        elif "education" in key or "degree" in key:
            profile["education"] = val
        elif "current skills" in key or "skills" in key:
            profile["current_skills_raw"] = val
            profile["current_skills"] = [
                s.strip() for s in re.split(r"[,;]+", val) if s.strip()
            ]
        elif "target" in key or "domain" in key or "role" in key:
            profile["target_domain"] = val
        elif "generated" in key or "date" in key:
            profile["generated_on"] = val
    return profile


def _split_top_sections(body: str) -> dict[str, str]:
    pattern = re.compile(r"^##\s+(\d+)\.\s+(.+?)\s*$", re.MULTILINE)
    matches = list(pattern.finditer(body))
    sections: dict[str, str] = {}
    for idx, m in enumerate(matches):
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(body)
        chunk = body[start:end].strip()
        chunk = re.sub(r"(?:\n---\s*)+$", "", chunk).strip()
        sections[m.group(1)] = chunk
    return sections


def _parse_skill_analysis(sec_text: str) -> dict[str, Any]:
    result: dict[str, Any] = {
        "strengths": [],
        "gaps": [],
        "readiness": {"level": "Unspecified", "rationale": ""},
        "priorities": [],
        "raw": sec_text,
    }
    if not sec_text:
        return result

    sub_pattern = re.compile(r"^###\s+(.+?)\s*$", re.MULTILINE)
    matches = list(sub_pattern.finditer(sec_text))
    for idx, m in enumerate(matches):
        heading = _clean_md_inline(m.group(1)).lower()
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(sec_text)
        block = sec_text[start:end].strip()

        if "strength" in heading:
            for item in _parse_bullet_lines(block):
                parsed = _split_item_title_desc(item)
                parsed["id"] = _make_id("str", parsed["title"])
                result["strengths"].append(parsed)
        elif "gap" in heading:
            for item in _parse_bullet_lines(block):
                parsed = _split_item_title_desc(item)
                parsed["id"] = _make_id("gap", parsed["title"])
                result["gaps"].append(parsed)
        elif "readiness" in heading:
            clean_block = _clean_md_inline(block)
            parts = re.split(r"\s*[-–—:]\s*", clean_block, maxsplit=1)
            result["readiness"] = {
                "level": (parts[0].strip() if parts else clean_block) or "Unspecified",
                "rationale": parts[1].strip() if len(parts) > 1 else "",
            }
        elif "priority" in heading or "focus" in heading:
            for item in _parse_bullet_lines(block):
                parsed = _split_item_title_desc(item)
                parsed["id"] = _make_id("pri", parsed["title"])
                result["priorities"].append(parsed)
    return result


def _parse_resource_item(raw: str) -> dict[str, str]:
    url_match = re.search(r"(https?://[^\s)>]+)", raw)
    url = url_match.group(1).rstrip(".,;") if url_match else ""
    label = raw.replace(url, "").strip() if url else raw
    if re.search(r"\[([^\]]+)\]\([^)]+\)", raw):
        label = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", raw)
    label = _clean_md_inline(label).rstrip(" -–—:")
    return {"label": label or url, "url": url}


def _parse_roadmap(sec_text: str) -> dict[str, Any]:
    phases: list[dict[str, Any]] = []
    if not sec_text:
        return {"phases": phases, "raw": ""}

    phase_pattern = re.compile(
        r"^#{2,3}\s+(Phase\s+\d+\s*:?\s*.+?)\s*$", re.MULTILINE | re.IGNORECASE
    )
    matches = list(phase_pattern.finditer(sec_text))
    for idx, m in enumerate(matches):
        full_title = _clean_md_inline(m.group(1))
        dur_match = re.search(r"\(([^)]+)\)\s*$", full_title)
        duration = dur_match.group(1).strip() if dur_match else ""
        title = re.sub(r"\s*\([^)]+\)\s*$", "", full_title).strip()

        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(sec_text)
        block = sec_text[start:end].strip()

        sub_blocks = re.split(
            r"^\*\*(Key Topics|Recommended Free/Open Resources|Recommended Resources|Free Resources|Measurable Milestone[s]?)\*\*\s*$",
            block,
            flags=re.MULTILINE | re.IGNORECASE,
        )

        topics: list[dict[str, str]] = []
        resources: list[dict[str, str]] = []
        milestones: list[dict[str, str]] = []

        i = 1
        while i + 1 < len(sub_blocks):
            label = sub_blocks[i].lower()
            bullets = _parse_bullet_lines(sub_blocks[i + 1].strip())
            if "topic" in label:
                for b in bullets:
                    text = _clean_md_inline(b)
                    topics.append({"id": _make_id(f"p{idx+1}_top", text), "text": text})
            elif "resource" in label:
                for b in bullets:
                    resources.append(_parse_resource_item(b))
            elif "milestone" in label:
                for b in bullets:
                    text = _clean_md_inline(b)
                    milestones.append({"id": _make_id(f"p{idx+1}_ms", text), "text": text})
            i += 2

        phases.append({
            "id": f"phase_{idx + 1}",
            "number": idx + 1,
            "title": title,
            "duration": duration,
            "topics": topics,
            "resources": resources,
            "milestones": milestones,
            "raw": block,
        })
    return {"phases": phases, "raw": sec_text}


def _parse_projects(sec_text: str) -> dict[str, Any]:
    projects: list[dict[str, Any]] = []
    if not sec_text:
        return {"projects": projects, "raw": ""}

    proj_pattern = re.compile(
        r"^#{2,3}\s+(Project\s+\d+\s*:?\s*.+?)\s*$", re.MULTILINE | re.IGNORECASE
    )
    matches = list(proj_pattern.finditer(sec_text))
    for idx, m in enumerate(matches):
        full_title = _clean_md_inline(m.group(1))
        title = re.sub(r"^Project\s+\d+\s*:\s*", "", full_title, flags=re.IGNORECASE).strip()
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(sec_text)
        block = sec_text[start:end].strip()

        sub_blocks = re.split(
            r"^\*\*(Problem Statement|Tech Stack|Architectural Components(?:\s*&\s*Implementation Steps)?|Implementation Steps|Resume Bullet Points)\*\*\s*$",
            block,
            flags=re.MULTILINE | re.IGNORECASE,
        )

        problem = ""
        tech_stack: list[str] = []
        steps: list[str] = []
        resume_bullets: list[str] = []

        i = 1
        while i + 1 < len(sub_blocks):
            label = sub_blocks[i].lower()
            content = sub_blocks[i + 1].strip()
            if "problem" in label:
                problem = _clean_md_inline(content)
            elif "tech stack" in label:
                tech_stack.extend(_clean_md_inline(b) for b in _parse_bullet_lines(content))
            elif "architectural" in label or "implementation" in label:
                for line in content.splitlines():
                    s = line.strip()
                    if s:
                        steps.append(_clean_md_inline(re.sub(r"^(?:\d+[.)]|[-*•])\s+", "", s)))
            elif "resume" in label:
                resume_bullets.extend(_clean_md_inline(b) for b in _parse_bullet_lines(content))
            i += 2

        projects.append({
            "id": f"project_{idx + 1}",
            "number": idx + 1,
            "title": title,
            "problem_statement": problem,
            "tech_stack": tech_stack,
            "steps": steps,
            "resume_bullets": resume_bullets,
            "raw": block,
        })
    return {"projects": projects, "raw": sec_text}


def _parse_markdown_table(block: str) -> list[dict[str, str]]:
    lines = [l.strip() for l in block.splitlines() if l.strip().startswith("|")]
    if len(lines) < 3:
        return []
    headers = [_clean_md_inline(h).lower() for h in lines[0].strip("|").split("|")]
    rows: list[dict[str, str]] = []
    for line in lines[2:]:
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) == len(headers):
            rows.append({headers[i]: cells[i] for i in range(len(headers))})
    return rows


def _parse_interview(sec_text: str) -> dict[str, Any]:
    result: dict[str, Any] = {
        "questions": [],
        "system_design": {"scenario": "", "approach": []},
        "star_story": {"situation": "", "task": "", "action": [], "result": ""},
        "checklist": [],
        "raw": sec_text,
    }
    if not sec_text:
        return result

    sub_pattern = re.compile(r"^#{2,3}\s+(.+?)\s*$", re.MULTILINE)
    matches = list(sub_pattern.finditer(sec_text))
    for idx, m in enumerate(matches):
        heading = _clean_md_inline(m.group(1)).lower()
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(sec_text)
        block = sec_text[start:end].strip()

        if "question" in heading and "system" not in heading and "scenario" not in heading:
            for q_idx, row in enumerate(_parse_markdown_table(block)):
                question = _clean_md_inline(row.get("question", ""))
                concept = _clean_md_inline(row.get("core concept", row.get("concept", "")))
                answer = _clean_md_inline(
                    row.get("expected technical answer", row.get("expected answer", row.get("answer", "")))
                )
                if question:
                    result["questions"].append({
                        "id": f"q_{q_idx + 1}",
                        "number": q_idx + 1,
                        "question": question,
                        "concept": concept,
                        "expected_answer": answer,
                    })
        elif "system design" in heading or "scenario" in heading:
            scen_match = re.search(
                r"\*\*Scenario:?\*\*\s*(.+?)(?=\*\*Architecture|\Z)",
                block,
                flags=re.DOTALL | re.IGNORECASE,
            )
            scenario = _clean_md_inline(scen_match.group(1)) if scen_match else ""
            arch_match = re.search(
                r"\*\*Architecture(?:\s+Approach)?\*\*\s*(.+)$",
                block,
                flags=re.DOTALL | re.IGNORECASE,
            )
            approach_raw = arch_match.group(1).strip() if arch_match else block
            approach_lines = [
                _clean_md_inline(re.sub(r"^(?:\d+[.)]|[-*•])\s+", "", l.strip()))
                for l in approach_raw.splitlines()
                if l.strip()
            ]
            result["system_design"] = {"scenario": scenario, "approach": approach_lines}
        elif "star" in heading or "behavioral" in heading or "storytelling" in heading:
            star: dict[str, Any] = {"situation": "", "task": "", "action": [], "result": ""}
            for label in ("Situation", "Task", "Result"):
                pat = re.compile(
                    rf"\*\*{label}\*\*\s*(?:[-–—:]\s*)?(.+?)(?=\*\*(?:Situation|Task|Action|Result)\*\*|\Z)",
                    flags=re.DOTALL | re.IGNORECASE,
                )
                found = pat.search(block)
                if found:
                    star[label.lower()] = _clean_md_inline(found.group(1))
            act_pat = re.compile(
                r"\*\*Action\*\*\s*(?:[-–—:]\s*)?(.+?)(?=\*\*Result\*\*|\Z)",
                flags=re.DOTALL | re.IGNORECASE,
            )
            act_found = act_pat.search(block)
            if act_found:
                star["action"] = [
                    _clean_md_inline(re.sub(r"^(?:\d+[.)]|[-*•])\s+", "", l.strip()))
                    for l in act_found.group(1).splitlines()
                    if l.strip()
                ]
            result["star_story"] = star
        elif "checklist" in heading or "30-day" in heading:
            for w_idx, row in enumerate(_parse_markdown_table(block)):
                week = _clean_md_inline(row.get("week", str(w_idx + 1)))
                focus = _clean_md_inline(row.get("focus", ""))
                tasks_clean = re.sub(r"<br\s*/?>", "\n", row.get("tasks", ""), flags=re.IGNORECASE)
                task_items = [
                    _clean_md_inline(re.sub(r"^[•\-*]\s*", "", line.strip()))
                    for line in tasks_clean.splitlines()
                    if line.strip()
                ]
                result["checklist"].append({
                    "id": _make_id(f"chk_{w_idx+1}", f"{week}:{focus}"),
                    "week": week,
                    "focus": focus,
                    "tasks": [t for t in task_items if t],
                })
    return result


def sanitize_markdown_for_export(markdown_text: str) -> str:
    """Removes internal/AI branding rows from exported Markdown reports."""
    cleaned_lines: list[str] = []
    for line in _normalize_text(markdown_text).splitlines():
        if line.startswith("# AI Career Mentor:"):
            cleaned_lines.append("# SkillBridge Career Progression Plan")
            continue
        if "Active LLM Provider" in line:
            continue
        cleaned_lines.append(line)
    return "\n".join(cleaned_lines).strip() + "\n"


def parse_career_report(markdown_text: str, slug: str = "") -> dict[str, Any]:
    """Parses a full career_plan_*.md document into structured sections."""
    normalized = _normalize_text(markdown_text)
    first_sec = re.search(r"^##\s+1\.\s+", normalized, flags=re.MULTILINE)
    header_block = normalized[: first_sec.start()] if first_sec else normalized[:1000]
    body = normalized[first_sec.start() :] if first_sec else normalized
    sections = _split_top_sections(body)

    return {
        "slug": slug,
        "profile": _parse_profile_table(header_block),
        "skill_analysis": _parse_skill_analysis(sections.get("1", "")),
        "roadmap": _parse_roadmap(sections.get("2", "")),
        "projects": _parse_projects(sections.get("3", "")),
        "interview": _parse_interview(sections.get("4", "")),
    }


# ---------------------------------------------------------------------------
# Plan Storage, Progress Persistence & Pipeline Execution
# ---------------------------------------------------------------------------


def slugify_name(name: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", name.strip().lower()).strip("_")
    return cleaned or "candidate"


def _read_all_progress(base_dir: Path) -> dict[str, Any]:
    path = base_dir / PROGRESS_FILENAME
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def _write_all_progress(base_dir: Path, data: dict[str, Any]) -> None:
    (base_dir / PROGRESS_FILENAME).write_text(
        json.dumps(data, indent=2), encoding="utf-8"
    )


def get_plan_progress(slug: str, base_dir: Path = BASE_DIR) -> dict[str, list[str]]:
    entry = _read_all_progress(base_dir).get(slug, {})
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
        completed_count = len(set(progress["completed_topics"])) + len(
            set(progress["completed_checklist"])
        )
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


def delete_plan(slug: str, base_dir: Path = BASE_DIR) -> bool:
    safe_slug = re.sub(r"[^a-zA-Z0-9_-]", "", slug)
    if not safe_slug:
        return False
    md_path = base_dir / f"career_plan_{safe_slug}.md"
    if not md_path.exists():
        return False
    md_path.unlink()
    all_progress = _read_all_progress(base_dir)
    if safe_slug in all_progress:
        del all_progress[safe_slug]
        _write_all_progress(base_dir, all_progress)
    return True


def run_career_pipeline(
    name: str,
    education: str,
    current_skills: str,
    target_domain: str,
    base_dir: Path = BASE_DIR,
    on_stage: Callable[[str, str], None] | None = None,
) -> dict[str, Any]:
    """Executes the 4-stage sequential CrewAI pipeline from agents.py and tasks.py."""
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
        agents=[skill_analyzer, roadmap_generator, projects_mentor, interview_coach],
        tasks=[task_skill_analysis, task_roadmap, task_projects, task_interview],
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
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    report_content = f"""# SkillBridge Career Progression Plan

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
    (base_dir / f"career_plan_{slug}.md").write_text(report_content, encoding="utf-8")
    return load_plan(slug, base_dir=base_dir) or {"slug": slug, "markdown": report_content}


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

        threading.Thread(target=_worker, daemon=True).start()
        return dict(job)

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            job = self._jobs.get(job_id)
            return dict(job) if job else None


# ---------------------------------------------------------------------------
# Natural-Language Plan Insights & Practice Feedback
# ---------------------------------------------------------------------------


def _sanitize_output_text(text: str) -> str:
    return _TECHNICAL_TERM_RE.sub("the platform", text).strip()


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    else:
        brace_match = re.search(r"(\{.*\})", cleaned, flags=re.DOTALL)
        if brace_match:
            cleaned = brace_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    try:
        from json_repair import repair_json

        repaired = repair_json(cleaned, return_objects=True)
        if isinstance(repaired, dict):
            return repaired
    except Exception:
        pass

    raise InsightsUnavailableError(
        "We couldn't organize those insights cleanly. Please try rephrasing your request."
    )


def _call_groq(system_prompt: str, user_prompt: str) -> str:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key or "your_" in api_key:
        raise InsightsUnavailableError(
            "Career insights are not configured yet. Please add your service key in the environment settings."
        )
    model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip()
    if model.startswith("groq/"):
        model = model[len("groq/") :]

    from openai import OpenAI

    client = OpenAI(
        api_key=api_key,
        base_url="https://api.groq.com/openai/v1",
        timeout=30.0,
    )
    response = client.chat.completions.create(
        model=model,
        temperature=0.2,
        max_tokens=1200,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    return (response.choices[0].message.content or "").strip()


def _call_gemini(system_prompt: str, user_prompt: str) -> str:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or "your_" in api_key:
        raise InsightsUnavailableError(
            "Career insights are not configured yet. Please add your service key in the environment settings."
        )
    model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip()
    model = model.replace("gemini/", "")

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=model,
        contents=user_prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0.2,
            max_output_tokens=1200,
        ),
    )
    return (response.text or "").strip()


def default_completer(system_prompt: str, user_prompt: str) -> str:
    """Executes a direct completion using .env settings, falling back if an alternate key exists."""
    load_dotenv(override=True)
    provider = os.getenv("LLM_PROVIDER", "groq").lower().strip()
    if provider not in {"groq", "gemini"}:
        raise InsightsUnavailableError(
            "Career insights are temporarily unavailable. Please check your configuration."
        )

    order = [provider, "gemini" if provider == "groq" else "groq"]
    runners = {"groq": _call_groq, "gemini": _call_gemini}

    last_exc: Exception | None = None
    for idx, candidate in enumerate(order):
        key_name = "GROQ_API_KEY" if candidate == "groq" else "GEMINI_API_KEY"
        key_val = os.getenv(key_name, "").strip()
        if idx > 0 and (not key_val or "your_" in key_val):
            continue
        try:
            return runners[candidate](system_prompt, user_prompt)
        except InsightsUnavailableError as exc:
            last_exc = exc
        except Exception as exc:
            last_exc = exc

    if isinstance(last_exc, InsightsUnavailableError):
        raise last_exc
    raise InsightsUnavailableError(
        "We couldn't generate insights right now. Please try again in a moment."
    ) from last_exc


def _build_plan_digest(plan: dict[str, Any]) -> str:
    profile = plan.get("profile", {})
    analysis = plan.get("skill_analysis", {})
    roadmap = plan.get("roadmap", {})
    projects = plan.get("projects", {})
    interview = plan.get("interview", {})
    progress = plan.get("progress", {})

    completed_topics = set(progress.get("completed_topics", []))
    completed_checklist = set(progress.get("completed_checklist", []))

    lines = [
        f"Candidate: {profile.get('name', '')}",
        f"Education: {profile.get('education', '')}",
        f"Current Skills: {', '.join(profile.get('current_skills', []))}",
        f"Target Role: {profile.get('target_domain', '')}",
        f"Readiness Level: {analysis.get('readiness', {}).get('level', '')} - {analysis.get('readiness', {}).get('rationale', '')}",
        "",
        "Strengths:",
        *[f"- {s['title']}: {s.get('description', '')}" for s in analysis.get("strengths", [])],
        "",
        "Skill Gaps:",
        *[f"- {g['title']}: {g.get('description', '')}" for g in analysis.get("gaps", [])],
        "",
        "Priority Focus Areas:",
        *[f"- {p['title']}: {p.get('description', '')}" for p in analysis.get("priorities", [])],
        "",
        "Roadmap Phases:",
    ]

    for phase in roadmap.get("phases", []):
        lines.append(f"## {phase['title']} ({phase.get('duration', '')})")
        for topic in phase.get("topics", []):
            mark = "[done]" if topic["id"] in completed_topics else "[todo]"
            lines.append(f"  {mark} Topic: {topic['text']}")
        for ms in phase.get("milestones", []):
            lines.append(f"  Milestone: {ms['text']}")

    lines.append("")
    lines.append("Portfolio Projects:")
    for proj in projects.get("projects", []):
        lines.append(f"## Project {proj['number']}: {proj['title']}")
        lines.append(f"  Problem: {proj.get('problem_statement', '')}")
        lines.append(f"  Stack: {'; '.join(proj.get('tech_stack', []))}")
        lines.append(f"  Resume Bullets: {'; '.join(proj.get('resume_bullets', []))}")

    lines.append("")
    lines.append("Interview Preparation:")
    for q in interview.get("questions", []):
        lines.append(f"- Q{q['number']}: {q['question']} (Concept: {q['concept']}) -> {q['expected_answer']}")

    sys_design = interview.get("system_design", {})
    if sys_design.get("scenario"):
        lines.append(f"- System Design Scenario: {sys_design['scenario']}")

    for chk in interview.get("checklist", []):
        mark = "[done]" if chk["id"] in completed_checklist else "[todo]"
        lines.append(f"  {mark} Week {chk['week']} ({chk['focus']}): {'; '.join(chk.get('tasks', []))}")

    return "\n".join(lines)


def explore_plan(
    plan: dict[str, Any],
    query: str,
    completer: CompleterFn | None = None,
) -> dict[str, Any]:
    """Answers a natural-language question or search query grounded in a career plan."""
    clean_query = (query or "").strip()
    if len(clean_query) < 2:
        raise InsightsValidationError("Please enter a question or topic from your plan to explore.")
    if len(clean_query) > 500:
        raise InsightsValidationError("Please keep your search query under 500 characters.")

    digest = _build_plan_digest(plan)
    system_prompt = (
        "You are a career plan analyst helping a user explore their personalized career progression plan. "
        "Answer strictly from the provided career plan data. Be concise, direct, and practical. "
        "Do NOT mention AI, language models, prompts, APIs, or system internals. "
        "If the question cannot be answered from the plan, state clearly that the plan doesn't cover that topic "
        "and suggest related topics that are in the plan. "
        "Respond ONLY with valid JSON matching this schema:\n"
        "{\n"
        '  "answer": "2-4 sentence direct answer",\n'
        '  "key_points": ["bullet 1", "bullet 2"],\n'
        '  "related_sections": [{"tab": "overview|roadmap|projects|interview", "label": "Section name"}],\n'
        '  "follow_up_topics": ["short topic 1", "short topic 2"]\n'
        "}"
    )
    user_prompt = f"CAREER PLAN DATA:\n{digest}\n\nUSER QUERY:\n{clean_query}"

    data = _extract_json_object((completer or default_completer)(system_prompt, user_prompt))
    answer = _sanitize_output_text(str(data.get("answer", ""))) or (
        "We couldn't find enough details in this plan to answer that."
    )
    key_points = [
        _sanitize_output_text(str(p))
        for p in data.get("key_points", [])
        if str(p).strip()
    ][:5]

    related_sections = []
    for sec in data.get("related_sections", []):
        if isinstance(sec, dict):
            tab = str(sec.get("tab", "overview")).lower().strip()
            if tab not in ALLOWED_TABS:
                tab = "overview"
            label = _sanitize_output_text(str(sec.get("label", tab.title())))
            if label:
                related_sections.append({"tab": tab, "label": label})

    follow_ups = [
        _sanitize_output_text(str(t))
        for t in data.get("follow_up_topics", [])
        if str(t).strip()
    ][:4]

    return {
        "query": clean_query,
        "answer": answer,
        "key_points": key_points,
        "related_sections": related_sections[:4],
        "follow_up_topics": follow_ups,
    }


def recommend_next_focus(
    plan: dict[str, Any],
    completer: CompleterFn | None = None,
) -> dict[str, Any]:
    """Generates tailored next-step recommendations based on current progress in the plan."""
    digest = _build_plan_digest(plan)
    system_prompt = (
        "You are a career progression advisor analyzing a learner's saved plan and completion state ([done] vs [todo]). "
        "Recommend the highest-impact next steps based on what remains unfinished. "
        "Do NOT mention AI, language models, prompts, or technical backend terms. "
        "Respond ONLY with valid JSON matching this schema:\n"
        "{\n"
        '  "summary": "2 sentence assessment of current progress and momentum",\n'
        '  "priority_next_steps": [\n'
        '    {"title": "Short action title", "reason": "Why this matters next", "target_tab": "overview|roadmap|projects|interview"}\n'
        "  ],\n"
        '  "suggested_project_focus": "1-2 sentences on which project or milestone to tackle next"\n'
        "}"
    )
    user_prompt = f"CAREER PLAN & PROGRESS:\n{digest}\n\nProvide the next focus recommendations."

    data = _extract_json_object((completer or default_completer)(system_prompt, user_prompt))
    steps = []
    for item in data.get("priority_next_steps", []):
        if isinstance(item, dict) and str(item.get("title", "")).strip():
            tab = str(item.get("target_tab", "roadmap")).lower().strip()
            if tab not in ALLOWED_TABS:
                tab = "roadmap"
            steps.append({
                "title": _sanitize_output_text(str(item["title"])),
                "reason": _sanitize_output_text(str(item.get("reason", ""))),
                "target_tab": tab,
            })

    return {
        "summary": _sanitize_output_text(
            str(data.get("summary", "Focus on your next unfinished roadmap milestones."))
        ),
        "priority_next_steps": steps[:4],
        "suggested_project_focus": _sanitize_output_text(
            str(data.get("suggested_project_focus", ""))
        ),
    }


def evaluate_practice_answer(
    plan: dict[str, Any],
    question_id: str,
    user_answer: str,
    completer: CompleterFn | None = None,
) -> dict[str, Any]:
    """Evaluates a candidate's practice response against an interview question in the plan."""
    clean_answer = (user_answer or "").strip()
    if len(clean_answer) < 10:
        raise InsightsValidationError(
            "Please write a slightly more detailed answer (at least a sentence) before checking."
        )
    if len(clean_answer) > 3000:
        raise InsightsValidationError("Please keep your practice answer under 3000 characters.")

    interview = plan.get("interview", {})
    target_question = next(
        (q for q in interview.get("questions", []) if q["id"] == question_id),
        None,
    )
    if not target_question and question_id == "system_design":
        sys_design = interview.get("system_design", {})
        if sys_design.get("scenario"):
            target_question = {
                "id": "system_design",
                "question": sys_design["scenario"],
                "concept": "System Architecture & Scalability",
                "expected_answer": "; ".join(sys_design.get("approach", [])),
            }

    if not target_question:
        raise InsightsValidationError("The selected practice question could not be found in this plan.")

    system_prompt = (
        "You are an experienced engineering hiring manager reviewing a candidate's practice interview response. "
        "Give constructive, specific, encouraging feedback comparing their answer to the core technical expectations. "
        "Do NOT mention AI, language models, or internal scoring systems. "
        "Respond ONLY with valid JSON matching this schema:\n"
        "{\n"
        '  "verdict": "Strong | Developing | Needs Work",\n'
        '  "strengths": ["What was accurate or clear"],\n'
        '  "missing_points": ["Important technical detail to include"],\n'
        '  "refined_example": "A crisp, interview-ready 2-3 sentence version of their answer"\n'
        "}"
    )
    user_prompt = (
        f"TARGET ROLE: {plan.get('profile', {}).get('target_domain', '')}\n"
        f"QUESTION: {target_question['question']}\n"
        f"CORE CONCEPT: {target_question.get('concept', '')}\n"
        f"REFERENCE EXPECTATIONS: {target_question.get('expected_answer', '')}\n\n"
        f"CANDIDATE PRACTICE ANSWER:\n{clean_answer}"
    )

    data = _extract_json_object((completer or default_completer)(system_prompt, user_prompt))
    verdict = str(data.get("verdict", "Developing")).strip()
    if verdict not in {"Strong", "Developing", "Needs Work"}:
        verdict = "Developing"

    return {
        "question_id": question_id,
        "verdict": verdict,
        "strengths": [
            _sanitize_output_text(str(s))
            for s in data.get("strengths", [])
            if str(s).strip()
        ][:4],
        "missing_points": [
            _sanitize_output_text(str(m))
            for m in data.get("missing_points", [])
            if str(m).strip()
        ][:4],
        "refined_example": _sanitize_output_text(str(data.get("refined_example", ""))),
    }


# ---------------------------------------------------------------------------
# Starlette Application & Routes
# ---------------------------------------------------------------------------


async def _read_json_body(request: Request) -> dict[str, Any]:
    try:
        data = await request.json()
    except Exception as exc:
        raise ValueError("Please provide valid input details.") from exc
    if not isinstance(data, dict):
        raise ValueError("Please provide valid input details.")
    return data


def create_app(
    base_dir: Path = BASE_DIR,
    completer: CompleterFn | None = None,
) -> Starlette:
    """Creates and configures the SkillBridge Starlette application."""
    job_manager = PlanJobManager(base_dir=base_dir)

    async def index(_request: Request) -> Response:
        index_path = FRONTEND_DIST / "index.html"
        if index_path.exists():
            return FileResponse(index_path)
        return Response(
            "SkillBridge workspace UI has not been built yet.",
            media_type="text/plain",
        )

    async def get_plans(_request: Request) -> JSONResponse:
        return JSONResponse({"plans": list_saved_plans(base_dir=base_dir)})

    async def get_plan_detail(request: Request) -> JSONResponse:
        plan = load_plan(request.path_params["slug"], base_dir=base_dir)
        if not plan:
            return JSONResponse({"error": "We couldn't find that career plan."}, status_code=404)
        return JSONResponse({"plan": plan})

    async def remove_plan(request: Request) -> JSONResponse:
        deleted = delete_plan(request.path_params["slug"], base_dir=base_dir)
        if not deleted:
            return JSONResponse({"error": "We couldn't find that career plan."}, status_code=404)
        return JSONResponse({"deleted": True})

    async def export_plan(request: Request) -> Response:
        plan = load_plan(request.path_params["slug"], base_dir=base_dir)
        if not plan:
            return JSONResponse({"error": "We couldn't find that career plan."}, status_code=404)
        filename = f"skillbridge_plan_{plan['slug']}.md"
        return Response(
            content=plan["markdown"],
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    async def generate_plan(request: Request) -> JSONResponse:
        try:
            payload = await _read_json_body(request)
        except ValueError as err:
            return JSONResponse({"error": str(err)}, status_code=400)

        name = str(payload.get("name", "")).strip()
        education = str(payload.get("education", "")).strip()
        current_skills = str(payload.get("current_skills", "")).strip()
        target_domain = str(payload.get("target_domain", "")).strip()

        if not name or not education or not current_skills or not target_domain:
            return JSONResponse(
                {"error": "Please fill in your name, education, current skills, and target role."},
                status_code=400,
            )

        if any(len(val) > 300 for val in (name, education, target_domain)) or len(current_skills) > 800:
            return JSONResponse(
                {"error": "One or more fields are too long. Please shorten them and try again."},
                status_code=400,
            )

        job = job_manager.start_job(
            name=name,
            education=education,
            current_skills=current_skills,
            target_domain=target_domain,
        )
        return JSONResponse({"job": job}, status_code=202)

    async def get_job_status(request: Request) -> JSONResponse:
        job = job_manager.get_job(request.path_params["job_id"])
        if not job:
            return JSONResponse({"error": "We couldn't find that plan creation task."}, status_code=404)
        return JSONResponse({"job": job})

    async def put_plan_progress(request: Request) -> JSONResponse:
        slug = request.path_params["slug"]
        if not load_plan(slug, base_dir=base_dir):
            return JSONResponse({"error": "We couldn't find that career plan."}, status_code=404)
        try:
            payload = await _read_json_body(request)
        except ValueError as err:
            return JSONResponse({"error": str(err)}, status_code=400)
        return JSONResponse({"progress": update_plan_progress(slug, payload, base_dir=base_dir)})

    async def post_explore(request: Request) -> JSONResponse:
        plan = load_plan(request.path_params["slug"], base_dir=base_dir)
        if not plan:
            return JSONResponse({"error": "We couldn't find that career plan."}, status_code=404)
        try:
            payload = await _read_json_body(request)
            result = explore_plan(plan, str(payload.get("query", "")), completer=completer)
            return JSONResponse({"result": result})
        except (ValueError, InsightsValidationError) as err:
            return JSONResponse({"error": str(err)}, status_code=400)
        except InsightsUnavailableError as err:
            return JSONResponse({"error": str(err)}, status_code=503)

    async def post_focus(request: Request) -> JSONResponse:
        plan = load_plan(request.path_params["slug"], base_dir=base_dir)
        if not plan:
            return JSONResponse({"error": "We couldn't find that career plan."}, status_code=404)
        try:
            return JSONResponse({"result": recommend_next_focus(plan, completer=completer)})
        except InsightsUnavailableError as err:
            return JSONResponse({"error": str(err)}, status_code=503)

    async def post_evaluate_answer(request: Request) -> JSONResponse:
        plan = load_plan(request.path_params["slug"], base_dir=base_dir)
        if not plan:
            return JSONResponse({"error": "We couldn't find that career plan."}, status_code=404)
        try:
            payload = await _read_json_body(request)
            result = evaluate_practice_answer(
                plan,
                str(payload.get("question_id", "")).strip(),
                str(payload.get("answer", "")),
                completer=completer,
            )
            return JSONResponse({"result": result})
        except (ValueError, InsightsValidationError) as err:
            return JSONResponse({"error": str(err)}, status_code=400)
        except InsightsUnavailableError as err:
            return JSONResponse({"error": str(err)}, status_code=503)

    routes: list[Any] = [
        Route("/", index, methods=["GET"]),
        Route("/api/plans", get_plans, methods=["GET"]),
        Route("/api/plans/generate", generate_plan, methods=["POST"]),
        Route("/api/plans/{slug}", get_plan_detail, methods=["GET"]),
        Route("/api/plans/{slug}", remove_plan, methods=["DELETE"]),
        Route("/api/plans/{slug}/export", export_plan, methods=["GET"]),
        Route("/api/plans/{slug}/progress", put_plan_progress, methods=["PUT"]),
        Route("/api/plans/{slug}/explore", post_explore, methods=["POST"]),
        Route("/api/plans/{slug}/focus", post_focus, methods=["POST"]),
        Route("/api/plans/{slug}/evaluate-answer", post_evaluate_answer, methods=["POST"]),
        Route("/api/jobs/{job_id}", get_job_status, methods=["GET"]),
    ]

    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        routes.append(Mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets"))

    return Starlette(debug=False, routes=routes)


app = create_app()


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("app:app", host="127.0.0.1", port=port, reload=False)
