import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'

import type { PipelineRun } from '../api/pipelines'
import {
  createRecipeFromRun,
  deleteAnalysisRecipe,
  listProjectRecipes,
  runAnalysisRecipe,
  type AnalysisRecipe,
} from '../api/recipes'
import { errorMessage } from '../api/projects'

type RecipePanelProps = {
  projectId: string | null
  datasetId: string | null
  run: PipelineRun | null
  onRunCreated: (run: PipelineRun) => void
}

const TERMINAL = new Set(['succeeded', 'failed', 'cancelled'])

export function RecipePanel({ projectId, datasetId, run, onRunCreated }: RecipePanelProps) {
  const { t } = useTranslation()
  const [recipes, setRecipes] = useState<AnalysisRecipe[]>([])
  const [name, setName] = useState('')
  const [stepSelections, setStepSelections] = useState<Record<string, string>>({})
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const load = useCallback(async () => {
    if (!projectId) {
      setRecipes([])
      return
    }
    try {
      const data = await listProjectRecipes(projectId)
      setRecipes(Array.isArray(data) ? data : [])
    } catch {
      setRecipes([])
    }
  }, [projectId])

  useEffect(() => {
    void load()
  }, [load])

  function stepFor(recipe: AnalysisRecipe): string {
    return stepSelections[recipe.id] ?? recipe.recipe.steps?.[0]?.key ?? ''
  }

  async function save() {
    if (!run) return
    setBusy(true)
    setError(null)
    setNotice(null)
    try {
      const recipe = await createRecipeFromRun(
        run.id,
        name.trim() || `${run.dataset_id.slice(0, 8)} recipe`,
      )
      setName('')
      setNotice(t('pipelinePage.recipes.saved', { name: recipe.name }))
      await load()
    } catch (caught) {
      setError(errorMessage(caught))
    } finally {
      setBusy(false)
    }
  }

  async function execute(recipe: AnalysisRecipe, fromStep?: string) {
    setBusy(true)
    setError(null)
    setNotice(null)
    try {
      const response = await runAnalysisRecipe(recipe.id, fromStep)
      if (!datasetId || response.run.dataset_id === datasetId) {
        onRunCreated(response.run)
      }
      setNotice(
        response.from_step_used
          ? t('pipelinePage.recipes.rerunStarted', { step: fromStep })
          : t('pipelinePage.recipes.runStarted'),
      )
    } catch (caught) {
      setError(errorMessage(caught))
    } finally {
      setBusy(false)
    }
  }

  async function remove(recipe: AnalysisRecipe) {
    if (!window.confirm(t('pipelinePage.recipes.confirmDelete', { name: recipe.name }))) {
      return
    }
    setBusy(true)
    setError(null)
    try {
      await deleteAnalysisRecipe(recipe.id)
      await load()
    } catch (caught) {
      setError(errorMessage(caught))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="card" data-testid="recipe-panel" aria-label={t('pipelinePage.recipes.title')}>
      <h2>{t('pipelinePage.recipes.title')}</h2>
      <p className="muted">{t('pipelinePage.recipes.hint')}</p>
      {run && TERMINAL.has(run.status) ? (
        <div className="inline-form">
          <input
            className="input"
            aria-label={t('pipelinePage.recipes.nameLabel')}
            placeholder={t('pipelinePage.recipes.namePlaceholder')}
            value={name}
            onChange={(event) => setName(event.target.value)}
            disabled={busy}
          />
          <button className="btn" type="button" onClick={() => void save()} disabled={busy}>
            {busy ? t('pipelinePage.recipes.saving') : t('pipelinePage.recipes.save')}
          </button>
        </div>
      ) : (
        <p className="muted">{t('pipelinePage.recipes.saveHint')}</p>
      )}
      {error ? (
        <p className="error-text" role="alert">
          {error}
        </p>
      ) : null}
      {notice ? (
        <p className="muted" role="status">
          {notice}
        </p>
      ) : null}
      {recipes.length === 0 ? (
        <p className="muted">{t('pipelinePage.recipes.empty')}</p>
      ) : (
        <ul className="recipe-list">
          {recipes.map((recipe) => (
            <li key={recipe.id} data-testid={`recipe-${recipe.id}`}>
              <div>
                <strong>{recipe.name}</strong>
                <p className="muted">
                  {recipe.recipe.dataset_name ?? recipe.source_dataset_id} ·{' '}
                  {recipe.recipe.source_kind ?? 'file'}
                  {recipe.recipe.chart_id ? ` · ${recipe.recipe.chart_id}` : ''}
                </p>
              </div>
              <div className="recipe-actions">
                <button
                  className="btn"
                  type="button"
                  onClick={() => void execute(recipe)}
                  disabled={busy}
                >
                  {t('pipelinePage.recipes.run')}
                </button>
                {recipe.recipe.steps?.length ? (
                  <>
                    <select
                      className="input"
                      aria-label={t('pipelinePage.recipes.fromStep')}
                      value={stepFor(recipe)}
                      onChange={(event) =>
                        setStepSelections((current) => ({
                          ...current,
                          [recipe.id]: event.target.value,
                        }))
                      }
                      disabled={busy}
                    >
                      {recipe.recipe.steps.map((step) => (
                        <option key={step.key} value={step.key}>
                          {step.name}
                        </option>
                      ))}
                    </select>
                    <button
                      className="btn"
                      type="button"
                      onClick={() => void execute(recipe, stepFor(recipe))}
                      disabled={busy || !stepFor(recipe)}
                    >
                      {t('pipelinePage.recipes.rerun')}
                    </button>
                  </>
                ) : null}
                <button
                  className="btn"
                  type="button"
                  onClick={() => void remove(recipe)}
                  disabled={busy}
                >
                  {t('pipelinePage.recipes.delete')}
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
