import type { PipelineRun } from './pipelines'
import { request } from './projects'

export type RecipeStep = {
  key: string
  name: string
  position: number
}

export type AnalysisRecipe = {
  id: string
  project_id: string
  name: string
  source_run_id: string | null
  source_dataset_id: string
  recipe: {
    version: number
    dataset_id: string
    dataset_name?: string
    source_kind?: string
    sql_query?: string | null
    sql_label?: string | null
    clean_steps?: unknown[]
    chart_id?: string | null
    steps?: RecipeStep[]
    report?: {
      language?: string
      template?: string
      conclusion?: string | null
      include_chart?: boolean
    }
    [key: string]: unknown
  }
  created_at: string
  updated_at: string
}

export type RecipeRunResponse = {
  recipe_id: string
  from_step_used: boolean
  run: PipelineRun
}

export async function listProjectRecipes(
  projectId: string,
  limit = 50,
): Promise<AnalysisRecipe[]> {
  return request<AnalysisRecipe[]>(`/api/projects/${projectId}/recipes?limit=${limit}`)
}

export async function createRecipeFromRun(
  runId: string,
  name?: string,
): Promise<AnalysisRecipe> {
  return request<AnalysisRecipe>(`/api/pipeline-runs/${runId}/recipes`, {
    method: 'POST',
    body: JSON.stringify({ name: name?.trim() || null }),
  })
}

export async function runAnalysisRecipe(
  recipeId: string,
  fromStep?: string | null,
): Promise<RecipeRunResponse> {
  return request<RecipeRunResponse>(`/api/recipes/${recipeId}/run`, {
    method: 'POST',
    body: JSON.stringify({ from_step: fromStep || null }),
  })
}

export async function deleteAnalysisRecipe(recipeId: string): Promise<void> {
  await request<unknown>(`/api/recipes/${recipeId}`, { method: 'DELETE' })
}
