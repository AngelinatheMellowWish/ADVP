import type { CleanStep } from './cleaning'
import { request, requestText, type ChartIntent } from './projects'

export type PipelineStep = {
  id: string
  key: string
  name: string
  position: number
  status: string
  attempts: number
  placeholder: boolean
  output: Record<string, unknown>
  error: string | null
  started_at: string | null
  finished_at: string | null
}

export type PipelineRun = {
  id: string
  dataset_id: string
  project_id: string
  parent_run_id: string | null
  status: string
  current_step: string | null
  pause_requested: boolean
  cancel_requested: boolean
  options: Record<string, unknown>
  error: string | null
  created_at: string
  started_at: string | null
  finished_at: string | null
  steps: PipelineStep[]
}

export type PipelineRunSummary = {
  id: string
  dataset_id: string
  parent_run_id: string | null
  status: string
  current_step: string | null
  error: string | null
  created_at: string
  finished_at: string | null
}

export type CreatePipelineInput = {
  intent?: ChartIntent | null
  provider_id?: string | null
  max_reselects?: number
  clean_steps?: CleanStep[]
  confirm_high_risk?: boolean
  report_language?: 'zh' | 'en'
  report_template?: 'standard' | 'compact'
  report_conclusion?: string | null
  report_include_chart?: boolean
  auto_start?: boolean
}

export type ReportSection =
  | 'overview'
  | 'quality'
  | 'analysis'
  | 'charts'
  | 'pipeline'
  | 'repro'
  | 'conclusion'

export const DEFAULT_REPORT_OUTLINE: ReportSection[] = [
  'overview',
  'quality',
  'analysis',
  'charts',
  'pipeline',
  'repro',
  'conclusion',
]

export type ReportChartLineage = {
  selection_id: string
  dataset_id: string
  dataset_name?: string | null
  chart_id: string
  parent_selection_id: string | null
  source?: string
}

export type ReportChartCapture = {
  selection_id: string
  chart_id: string
  file: string | null
  captured: boolean
  note: string | null
}

export type ReportDataSource = {
  dataset_id: string
  name: string
  role: 'working' | 'chart' | string
  kind: string
  format: string
  source_kind: string
  location: string | null
  source_path: string
  sha256: string
  size_bytes: number
  mtime: string | null
  row_count: number
  sampled: boolean
  derived_from?: string | null
}

export type ReportManifest = {
  app_version: string
  generated_at: string
  run_id: string
  project_id: string
  dataset_id: string
  dataset_name: string
  source_sha256: string
  chart_id: string | null
  chart_selection_ids?: string[]
  chart_lineage?: ReportChartLineage[]
  charts?: ReportChartCapture[]
  data_sources?: ReportDataSource[]
  language: 'zh' | 'en'
  template: 'standard' | 'compact'
  outline: ReportSection[]
  custom_sections?: ReportCustomSection[]
  files: Record<string, string | null>
  trace_url: string
}

export type ReportCustomSection = {
  key: string
  title: string
  body: string
  position: number
  include_charts: boolean
}

export type ReportRegenerateInput = {
  language: 'zh' | 'en'
  template: 'standard' | 'compact'
  conclusion?: string | null
  include_chart?: boolean
  outline?: ReportSection[]
  chart_selection_ids?: string[]
  custom_sections?: ReportCustomSection[]
}

export type ReportRegenerateResponse = {
  run: PipelineRun
  report: {
    markdown: string
    html: string
    pdf: string
    [key: string]: unknown
  }
}

export async function createPipelineRun(
  datasetId: string,
  input: CreatePipelineInput = {},
): Promise<PipelineRun> {
  return request<PipelineRun>(`/api/datasets/${datasetId}/pipeline-runs`, {
    method: 'POST',
    body: JSON.stringify({
      intent: input.intent ?? null,
      provider_id: input.provider_id ?? null,
      max_reselects: input.max_reselects ?? 2,
      clean_steps: input.clean_steps ?? [],
      confirm_high_risk: input.confirm_high_risk ?? false,
      report_language: input.report_language ?? 'zh',
      report_template: input.report_template ?? 'standard',
      report_conclusion: input.report_conclusion ?? null,
      report_include_chart: input.report_include_chart ?? true,
      auto_start: input.auto_start ?? true,
    }),
  })
}

export async function regeneratePipelineReport(
  runId: string,
  input: ReportRegenerateInput,
): Promise<ReportRegenerateResponse> {
  return request<ReportRegenerateResponse>(`/api/pipeline-runs/${runId}/report`, {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export async function previewPipelineReport(
  runId: string,
  input: ReportRegenerateInput,
): Promise<string> {
  return requestText(`/api/pipeline-runs/${runId}/report/preview`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(input),
  })
}

export async function listPipelineRuns(
  datasetId: string,
  limit = 20,
): Promise<PipelineRunSummary[]> {
  return request<PipelineRunSummary[]>(
    `/api/datasets/${datasetId}/pipeline-runs?limit=${limit}`,
  )
}

export async function getPipelineRun(runId: string): Promise<PipelineRun> {
  return request<PipelineRun>(`/api/pipeline-runs/${runId}`)
}

export async function getReportManifest(runId: string): Promise<ReportManifest> {
  return request<ReportManifest>(`/api/pipeline-runs/${runId}/report/manifest`)
}

export async function getReportMarkdown(runId: string): Promise<string> {
  const response = await fetch(`/api/pipeline-runs/${runId}/report?format=md`)
  if (!response.ok) throw new Error(`report unavailable (HTTP ${response.status})`)
  return response.text()
}

export function reportDownloadUrl(
  runId: string,
  format: 'md' | 'html' | 'pdf' | 'docx',
): string {
  return `/api/pipeline-runs/${runId}/report?format=${format}`
}

export function reportPackageUrl(runId: string, includeDerived = false): string {
  return `/api/pipeline-runs/${runId}/report/package?include_derived=${includeDerived}`
}

export async function pausePipelineRun(runId: string): Promise<PipelineRun> {
  return request<PipelineRun>(`/api/pipeline-runs/${runId}/pause`, { method: 'POST' })
}

export async function resumePipelineRun(runId: string): Promise<PipelineRun> {
  return request<PipelineRun>(`/api/pipeline-runs/${runId}/resume`, { method: 'POST' })
}

export async function cancelPipelineRun(runId: string): Promise<PipelineRun> {
  return request<PipelineRun>(`/api/pipeline-runs/${runId}/cancel`, { method: 'POST' })
}

export async function retryPipelineStep(
  runId: string,
  stepId: string,
): Promise<PipelineRun> {
  return request<PipelineRun>(`/api/pipeline-runs/${runId}/steps/${stepId}/retry`, {
    method: 'POST',
  })
}
