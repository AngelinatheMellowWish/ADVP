"""Saved analysis recipe endpoints."""

from __future__ import annotations

from typing import Any, NoReturn

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel, Field

from advp import recipes as recipe_service
from advp.api.deps import DbSession
from advp.models import AnalysisRecipe
from advp.pipelines import get_run, pipeline_detail, schedule_run

router = APIRouter(tags=["recipes"])


class RecipeCreate(BaseModel):
    name: str | None = Field(default=None, max_length=200)


class RecipeRunRequest(BaseModel):
    from_step: str | None = None


def _recipe_or_404(session: DbSession, recipe_id: str) -> AnalysisRecipe:
    recipe = recipe_service.get_recipe(session, recipe_id)
    if recipe is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "recipe_not_found", "message": f"recipe was not found: {recipe_id}"},
        )
    return recipe


def _recipe_dict(recipe: AnalysisRecipe) -> dict[str, Any]:
    return {
        "id": recipe.id,
        "project_id": recipe.project_id,
        "name": recipe.name,
        "source_run_id": recipe.source_run_id,
        "source_dataset_id": recipe.source_dataset_id,
        "recipe": recipe.recipe_json,
        "created_at": recipe.created_at,
        "updated_at": recipe.updated_at,
    }


def _raise_recipe(exc: recipe_service.RecipeError) -> NoReturn:
    raise HTTPException(
        status_code=exc.status_code,
        detail={"code": exc.code, "message": str(exc)},
    )


@router.post("/pipeline-runs/{run_id}/recipes", status_code=201)
def create_recipe_from_run(
    run_id: str,
    payload: RecipeCreate,
    session: DbSession,
) -> dict[str, Any]:
    run = get_run(session, run_id)
    if run is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "pipeline_run_not_found", "message": f"run was not found: {run_id}"},
        )
    try:
        recipe = recipe_service.recipe_from_run(session, run, name=payload.name)
    except recipe_service.RecipeError as exc:
        _raise_recipe(exc)
    return _recipe_dict(recipe)


@router.get("/projects/{project_id}/recipes")
def list_project_recipes(
    project_id: str,
    session: DbSession,
    limit: int = 50,
) -> list[dict[str, Any]]:
    return [
        _recipe_dict(item) for item in recipe_service.list_recipes(session, project_id, limit=limit)
    ]


@router.get("/recipes/{recipe_id}")
def get_recipe(recipe_id: str, session: DbSession) -> dict[str, Any]:
    return _recipe_dict(_recipe_or_404(session, recipe_id))


@router.delete("/recipes/{recipe_id}", status_code=204)
def delete_recipe(recipe_id: str, session: DbSession) -> None:
    recipe_service.delete_recipe(session, _recipe_or_404(session, recipe_id))


@router.post("/recipes/{recipe_id}/run")
def run_recipe(
    recipe_id: str,
    payload: RecipeRunRequest,
    background_tasks: BackgroundTasks,
    session: DbSession,
) -> dict[str, Any]:
    recipe = _recipe_or_404(session, recipe_id)
    try:
        run, from_step_used = recipe_service.run_recipe(
            session,
            recipe,
            from_step=payload.from_step,
        )
    except recipe_service.RecipeError as exc:
        _raise_recipe(exc)
    background_tasks.add_task(schedule_run, run.id)
    return {
        "recipe_id": recipe.id,
        "from_step_used": from_step_used,
        "run": pipeline_detail(session, run),
    }
