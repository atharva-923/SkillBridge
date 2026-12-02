"""
report_parser.py - Parses generated career_plan_*.md reports into structured JSON
suitable for the SkillBridge workspace while sanitizing internal/technical metadata.
"""

from __future__ import annotations

import hashlib
import re
from typing import Any


_DASH_TRANSLATION = str.maketrans({
    "\u2010": "-",
    "\u2011": "-",
    "\u2012": "-",
    "\u2013": "-",
    "\u2014": "-",
    "\u00a0": " ",
    "\u202f": " ",
})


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
        title = _clean_md_inline(match.group(1))
        desc = _clean_md_inline(match.group(2))
        return {"title": title, "description": desc}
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
    profile = {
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
        # Intentionally ignore internal metadata rows such as Active LLM Provider.
    return profile


def _split_top_sections(body: str) -> dict[str, str]:
    pattern = re.compile(r"^##\s+(\d+)\.\s+(.+?)\s*$", re.MULTILINE)
    matches = list(pattern.finditer(body))
    sections: dict[str, str] = {}
    for idx, m in enumerate(matches):
        sec_num = m.group(1)
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(body)
        sections[sec_num] = body[start:end].strip()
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
            level = parts[0].strip() if parts else clean_block
            rationale = parts[1].strip() if len(parts) > 1 else ""
            result["readiness"] = {"level": level or "Unspecified", "rationale": rationale}
        elif "priority" in heading or "focus" in heading:
            for item in _parse_bullet_lines(block):
                parsed = _split_item_title_desc(item)
                parsed["id"] = _make_id("pri", parsed["title"])
                result["priorities"].append(parsed)

    return result


def _parse_resource_item(raw: str) -> dict[str, str]:
    url_match = re.search(r"(https?://[^\s)>]+)", raw)
    url = url_match.group(1).rstrip(".,;") if url_match else ""
    label = raw
    if url:
        label = label.replace(url, "").strip()
    md_link = re.search(r"\[([^\]]+)\]\([^)]+\)", raw)
    if md_link:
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
            content = sub_blocks[i + 1].strip()
            bullets = _parse_bullet_lines(content)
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
                for b in _parse_bullet_lines(content):
                    tech_stack.append(_clean_md_inline(b))
            elif "architectural" in label or "implementation" in label:
                for line in content.splitlines():
                    s = line.strip()
                    if not s:
                        continue
                    steps.append(_clean_md_inline(re.sub(r"^(?:\d+[.)]|[-*•])\s+", "", s)))
            elif "resume" in label:
                for b in _parse_bullet_lines(content):
                    resume_bullets.append(_clean_md_inline(b))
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
        if len(cells) != len(headers):
            continue
        row = {headers[i]: cells[i] for i in range(len(headers))}
        rows.append(row)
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
            table_rows = _parse_markdown_table(block)
            for q_idx, row in enumerate(table_rows):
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
            table_rows = _parse_markdown_table(block)
            for w_idx, row in enumerate(table_rows):
                week = _clean_md_inline(row.get("week", str(w_idx + 1)))
                focus = _clean_md_inline(row.get("focus", ""))
                tasks_raw = row.get("tasks", "")
                tasks_clean = re.sub(r"<br\s*/?>", "\n", tasks_raw, flags=re.IGNORECASE)
                task_items = []
                for line in tasks_clean.splitlines():
                    cleaned = _clean_md_inline(re.sub(r"^[•\-*]\s*", "", line.strip()))
                    if cleaned:
                        task_items.append(cleaned)
                item_id = _make_id(f"chk_{w_idx+1}", f"{week}:{focus}")
                result["checklist"].append({
                    "id": item_id,
                    "week": week,
                    "focus": focus,
                    "tasks": task_items,
                })

    return result


def sanitize_markdown_for_export(markdown_text: str) -> str:
    """Removes internal/AI branding rows from exported Markdown reports."""
    lines = _normalize_text(markdown_text).splitlines()
    cleaned_lines: list[str] = []
    for line in lines:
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

    profile = _parse_profile_table(header_block)
    sections = _split_top_sections(body)

    skill_analysis = _parse_skill_analysis(sections.get("1", ""))
    roadmap = _parse_roadmap(sections.get("2", ""))
    projects = _parse_projects(sections.get("3", ""))
    interview = _parse_interview(sections.get("4", ""))

    return {
        "slug": slug,
        "profile": profile,
        "skill_analysis": skill_analysis,
        "roadmap": roadmap,
        "projects": projects,
        "interview": interview,
    }
