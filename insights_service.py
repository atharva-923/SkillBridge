"""
insights_service.py - Natural-language plan exploration, adaptive progress insights,
and interview answer evaluation integrated into SkillBridge's career workspace.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Callable

from dotenv import load_dotenv


CompleterFn = Callable[[str, str], str]

ALLOWED_TABS = {"overview", "roadmap", "projects", "interview"}

_TECHNICAL_TERM_RE = re.compile(
    r"\b(?:groq|gemini|openai|llama|llm|crewai|langchain|chatgpt|gpt-\d)\b",
    re.IGNORECASE,
)


class InsightsValidationError(ValueError):
    """Raised when user input is missing or invalid."""


class InsightsUnavailableError(RuntimeError):
    """Raised when the insight engine cannot fulfill a request."""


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

    fn = completer or default_completer
    raw = fn(system_prompt, user_prompt)
    data = _extract_json_object(raw)

    answer = _sanitize_output_text(str(data.get("answer", "")))
    if not answer:
        answer = "We couldn't find enough details in this plan to answer that."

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

    fn = completer or default_completer
    raw = fn(system_prompt, user_prompt)
    data = _extract_json_object(raw)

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
    target_question = None
    for q in interview.get("questions", []):
        if q["id"] == question_id:
            target_question = q
            break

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

    fn = completer or default_completer
    raw = fn(system_prompt, user_prompt)
    data = _extract_json_object(raw)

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
