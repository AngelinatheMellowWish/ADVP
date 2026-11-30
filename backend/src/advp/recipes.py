"""Reusable analysis recipes captured from pipeline runs."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from advp import pipelines as pipeline_service
from advp.models import AnalysisRecipe, Dataset, PipelineRun

RECIPE_VERSION = 1


class RecipeError(Exception):
    """A recipe cannot be created or executed."""

    def __init__(self, code: str, message: str, status_code: int = 422) -> None:
        super().__init__(message)
        self.code = code
        self.status_code = status_code


def _report_options(options: dict[str, Any]) -> dict[str, Any]:
    return {
        "language": options.get("report_language") or "zh",
        "template": options.get("report_template") or "standard",
        "conclusion": options.get("report_conclusion"),
        "include_chart": bool(options.get("report_include_chart", False)),
        "outline": options.get("report_outline"),
        "custom_sections": options.get("report_custom_sections")
        or options.get("custom_sections")
        or [],
    }


def recipe_from_run(
    session: Session,
    run: PipelineRun,
    *,
    name: str | None = None,
) -> AnalysisRecipe:
    """Capture the dataset, cleaning, chart, and report inputs of a run."""
    source = session.get(Dataset, run.dataset_id)
    working_id = str(run.options.get("working_dataset_id") or run.dataset_id)
    working = session.get(Dataset, working_id)
    if source is None and working is None:
        raise RecipeError("dataset_not_found", "the run dataset no longer exists", 404)
    anchor = source or working
    assert anchor is not None
    options = run.options or {}
    steps = pipeline_service.list_steps(session, run.id)
    selection_step = next((step for step in steps if step.key == "selection"), None)
    selection_output = (selection_step.output_json or {}) if selection_step else {}
    source_options = anchor.options or {}
    recipe = {
        "version": RECIPE_VERSION,
        "dataset_id": anchor.id,
        "working_dataset_id": working.id if working is not None else anchor.id,
        "dataset_name": anchor.name,
        "source_kind": source_options.get("source_kind") or "file",
        "sql_query": source_options.get("sql_query"),
        "sql_label": source_options.get("sql_label"),
        "clean_steps": options.get("clean_steps") or [],
        "confirm_high_risk": bool(options.get("confirm_high_risk")),
        "intent": options.get("intent"),
        "pipeline_steps": options.get("pipeline_steps"),
        "provider_id": options.get("provider_id"),
        "max_reselects": options.get("max_reselects"),
        "reuse_selection_id": selection_output.get("selection_id"),
        "chart_id": selection_output.get("chart_id"),
        "steps": [
            {"key": step.key, "name": step.name, "position": step.position} for step in steps
        ],
        "report": _report_options(options),
    }
    row = AnalysisRecipe(
        id=uuid.uuid4().hex,
        project_id=run.project_id,
        name=(name or f"{anchor.name} recipe")[:200],
        source_run_id=run.id,
        source_dataset_id=anchor.id,
        recipe_json=recipe,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def list_recipes(
    session: Session,
    project_id: str,
    *,
    limit: int = 50,
) -> list[AnalysisRecipe]:
    statement = (
        select(AnalysisRecipe)
        .where(AnalysisRecipe.project_id == project_id)
        .order_by(AnalysisRecipe.updated_at.desc())
        .limit(limit)
    )
    return list(session.scalars(statement).all())


def get_recipe(session: Session, recipe_id: str) -> AnalysisRecipe | None:
    return session.get(AnalysisRecipe, recipe_id)


def delete_recipe(session: Session, recipe: AnalysisRecipe) -> None:
    session.delete(recipe)
    session.commit()


def _run_options(recipe: AnalysisRecipe) -> dict[str, Any]:
    payload = recipe.recipe_json or {}
    report = payload.get("report") or {}
    raw = {
        "clean_steps": payload.get("clean_steps") or [],
        "confirm_high_risk": bool(payload.get("confirm_high_risk")),
        "intent": payload.get("intent"),
        "pipeline_steps": payload.get("pipeline_steps"),
        "provider_id": payload.get("provider_id"),
        "max_reselects": payload.get("max_reselects"),
        "reuse_selection_id": payload.get("reuse_selection_id"),
        "report_language": report.get("language") or "zh",
        "report_template": report.get("template") or "standard",
        "report_conclusion": report.get("conclusion"),
        "report_include_chart": bool(report.get("include_chart")),
        "report_outline": report.get("outline"),
        "report_custom_sections": report.get("custom_sections") or [],
        "recipe_id": recipe.id,
    }
    return {key: value for key, value in raw.items() if value is not None}


def run_recipe(
    session: Session,
    recipe: AnalysisRecipe,
    *,
    from_step: str | None = None,
) -> tuple[PipelineRun, bool]:
    """Create a run from a recipe, optionally rerunning a source step."""
    payload = recipe.recipe_json or {}
    dataset = session.get(Dataset, str(payload.get("dataset_id") or ""))
    if dataset is None:
        raise RecipeError(
            "dataset_not_found",
            "the recipe dataset no longer exists; re-import the source first",
            404,
        )
    if from_step and recipe.source_run_id:
        source_run = session.get(PipelineRun, recipe.source_run_id)
        if source_run is not None and source_run.status not in {
            "pending",
            "running",
            "paused",
        }:
            step = next(
                (
                    item
                    for item in pipeline_service.list_steps(session, source_run.id)
                    if item.key == from_step
                ),
                None,
            )
            if step is not None:
                child = pipeline_service.rerun_from_step(session, source_run, step)
                child.options = {**child.options, "recipe_id": recipe.id}
                session.commit()
                session.refresh(child)
                return child, True
    run = pipeline_service.create_run(
        session,
        dataset,
        options=_run_options(recipe),
    )
    return run, False
