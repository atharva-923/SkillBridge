"""
app.py - SkillBridge web application server.
Serves the career progression workspace UI and backend endpoints for
plan management, progress tracking, natural-language exploration,
next-focus recommendations, and interview practice feedback.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from insights_service import (
    CompleterFn,
    InsightsUnavailableError,
    InsightsValidationError,
    evaluate_practice_answer,
    explore_plan,
    recommend_next_focus,
)
from planner_service import (
    BASE_DIR,
    PlanJobManager,
    list_saved_plans,
    load_plan,
    update_plan_progress,
)


FRONTEND_DIST = Path(__file__).resolve().parent / "frontend" / "dist"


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
        plans = list_saved_plans(base_dir=base_dir)
        return JSONResponse({"plans": plans})

    async def get_plan_detail(request: Request) -> JSONResponse:
        slug = request.path_params["slug"]
        plan = load_plan(slug, base_dir=base_dir)
        if not plan:
            return JSONResponse(
                {"error": "We couldn't find that career plan."},
                status_code=404,
            )
        return JSONResponse({"plan": plan})

    async def export_plan(request: Request) -> Response:
        slug = request.path_params["slug"]
        plan = load_plan(slug, base_dir=base_dir)
        if not plan:
            return JSONResponse(
                {"error": "We couldn't find that career plan."},
                status_code=404,
            )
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
        job_id = request.path_params["job_id"]
        job = job_manager.get_job(job_id)
        if not job:
            return JSONResponse(
                {"error": "We couldn't find that plan creation task."},
                status_code=404,
            )
        return JSONResponse({"job": job})

    async def put_plan_progress(request: Request) -> JSONResponse:
        slug = request.path_params["slug"]
        plan = load_plan(slug, base_dir=base_dir)
        if not plan:
            return JSONResponse(
                {"error": "We couldn't find that career plan."},
                status_code=404,
            )
        try:
            payload = await _read_json_body(request)
        except ValueError as err:
            return JSONResponse({"error": str(err)}, status_code=400)

        updated = update_plan_progress(slug, payload, base_dir=base_dir)
        return JSONResponse({"progress": updated})

    async def post_explore(request: Request) -> JSONResponse:
        slug = request.path_params["slug"]
        plan = load_plan(slug, base_dir=base_dir)
        if not plan:
            return JSONResponse(
                {"error": "We couldn't find that career plan."},
                status_code=404,
            )
        try:
            payload = await _read_json_body(request)
            query = str(payload.get("query", ""))
            result = explore_plan(plan, query, completer=completer)
            return JSONResponse({"result": result})
        except (ValueError, InsightsValidationError) as err:
            return JSONResponse({"error": str(err)}, status_code=400)
        except InsightsUnavailableError as err:
            return JSONResponse({"error": str(err)}, status_code=503)

    async def post_focus(request: Request) -> JSONResponse:
        slug = request.path_params["slug"]
        plan = load_plan(slug, base_dir=base_dir)
        if not plan:
            return JSONResponse(
                {"error": "We couldn't find that career plan."},
                status_code=404,
            )
        try:
            result = recommend_next_focus(plan, completer=completer)
            return JSONResponse({"result": result})
        except InsightsUnavailableError as err:
            return JSONResponse({"error": str(err)}, status_code=503)

    async def post_evaluate_answer(request: Request) -> JSONResponse:
        slug = request.path_params["slug"]
        plan = load_plan(slug, base_dir=base_dir)
        if not plan:
            return JSONResponse(
                {"error": "We couldn't find that career plan."},
                status_code=404,
            )
        try:
            payload = await _read_json_body(request)
            question_id = str(payload.get("question_id", "")).strip()
            answer = str(payload.get("answer", ""))
            result = evaluate_practice_answer(
                plan, question_id, answer, completer=completer
            )
            return JSONResponse({"result": result})
        except (ValueError, InsightsValidationError) as err:
            return JSONResponse({"error": str(err)}, status_code=400)
        except InsightsUnavailableError as err:
            return JSONResponse({"error": str(err)}, status_code=503)

    routes = [
        Route("/", index, methods=["GET"]),
        Route("/api/plans", get_plans, methods=["GET"]),
        Route("/api/plans/generate", generate_plan, methods=["POST"]),
        Route("/api/plans/{slug}", get_plan_detail, methods=["GET"]),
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
