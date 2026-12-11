"""HTTP API + the browser page.

  GET  /                  the app (describe a process, review the map, enter times, get the workflow + proposal)
  GET  /api/examples      the 3 demo processes
  POST /api/map           {"title", "description"} -> process map (steps with rule / ai / human)
  POST /api/plan          {"map", "inputs"} -> estimate + n8n workflow JSON + proposal Markdown + validation result
  GET  /health
"""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import examples, llm
from .classify import Classifier, ModelClassifier, RuleClassifier, map_process
from .estimate import estimate
from .models import Estimate, Inputs, ProcessMap
from .n8n import build_workflow, validate_workflow
from .proposal import build_proposal

log = logging.getLogger(__name__)
STATIC = Path(__file__).resolve().parent / "static"
MAX_DESCRIPTION = 6000


class MapRequest(BaseModel):
    title: str = Field(default="My process", max_length=120)
    description: str = Field(min_length=1, max_length=MAX_DESCRIPTION)


class PlanRequest(BaseModel):
    map: ProcessMap
    inputs: Inputs


class PlanResponse(BaseModel):
    estimate: Estimate
    workflow: dict[str, Any]
    workflow_errors: list[str]
    proposal: str


def build_classifier(env: dict[str, str] | os._Environ[str] = os.environ) -> Classifier:
    model = llm.from_env(env)
    return ModelClassifier(model) if model else RuleClassifier()


def create_app(classifier: Classifier | None = None) -> FastAPI:
    clf = classifier or build_classifier()
    app = FastAPI(title="Automation finder", version="0.1.0")
    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "classifier": clf.name}

    @app.get("/api/examples")
    def list_examples() -> list[examples.Example]:
        return examples.EXAMPLES

    @app.post("/api/map")
    def map_(req: MapRequest) -> ProcessMap:
        try:
            return map_process(req.description, clf, title=req.title)
        except ValueError as ex:
            raise HTTPException(status_code=422, detail=str(ex)) from ex

    @app.post("/api/plan")
    def plan(req: PlanRequest) -> PlanResponse:
        est = estimate(req.map, req.inputs)
        wf = build_workflow(req.map)
        problems = validate_workflow(wf)
        if problems:  # a generator bug, never the user's fault: log it and still show the result with the problems
            log.error("generated workflow failed validation", extra={"problems": problems})
        return PlanResponse(estimate=est, workflow=wf, workflow_errors=problems, proposal=build_proposal(req.map, est))

    return app


def main() -> None:
    import uvicorn

    logging.basicConfig(level=logging.INFO)
    uvicorn.run(create_app(), host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "8000")))
