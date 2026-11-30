import { request } from './projects'

export type ProviderKind = 'openai' | 'anthropic'
export type EgressMode = 'metadata' | 'sample' | 'full'

export type Provider = {
  id: string
  name: string
  kind: ProviderKind
  base_url: string
  model: string
  organization: string | null
  project: string | null
  anthropic_version: string
  timeout_seconds: number
  max_retries: number
  proxy_url: string | null
  input_price_per_million: number
  output_price_per_million: number
  currency: string
  priority: number
  max_concurrency: number
  concurrency_wait_seconds: number
  task_budget: number
  is_default: boolean
  egress_mode: EgressMode
  sample_rows: number
  key_last4: string | null
  has_key: boolean
  header_names: string[]
  created_at: string
  updated_at: string
}

export type ProviderCreateInput = {
  name: string
  kind: ProviderKind
  base_url?: string | null
  model: string
  api_key?: string | null
  headers?: Record<string, string> | null
  organization?: string | null
  project?: string | null
  anthropic_version?: string
  timeout_seconds?: number
  max_retries?: number
  proxy_url?: string | null
  input_price_per_million?: number
  output_price_per_million?: number
  currency?: string
  priority?: number
  max_concurrency?: number
  concurrency_wait_seconds?: number
  task_budget?: number
  is_default?: boolean
  egress_mode?: EgressMode
  sample_rows?: number
  confirm_full_data?: boolean
}

export type ProviderUpdateInput = Partial<ProviderCreateInput> & {
  clear_key?: boolean
  clear_headers?: boolean
}

export type ProviderTestResult = {
  ok: boolean
  latency_ms: number
  models_supported: boolean
  message: string | null
}

export type ProviderModelsResult = {
  models: string[]
  latency_ms: number
}

export type ProviderUsageSummary = {
  provider_id: string
  days: number
  requests: number
  input_tokens: number
  output_tokens: number
  cached_tokens: number
  estimated_cost: number
  average_input_tokens: number
  average_output_tokens: number
}

export type ProviderCapabilityStatus = 'supported' | 'unsupported' | 'unknown'

export type ProviderCapabilities = {
  provider_id: string
  kind: string
  model: string
  source: 'matrix' | 'probe'
  capabilities: Record<'streaming' | 'json' | 'tool_use', ProviderCapabilityStatus>
  latency_ms?: number | null
  models_supported?: boolean | null
  message?: string | null
}

export type ProviderSecurityStatus = {
  credential_storage: string
  log_redaction: boolean
  full_egress_requires_confirmation: boolean
  key_scan: string
  providers_with_key: number
  providers_without_key: number
}

export type ProviderUsage = {
  id: string
  provider_id: string | null
  provider_name: string
  kind: string
  model: string
  operation: string
  input_tokens: number
  output_tokens: number
  cached_tokens: number
  latency_ms: number
  estimated_cost: number
  currency: string
  attempts: number
  created_at: string
}

export async function listProviders(): Promise<Provider[]> {
  return request<Provider[]>('/api/providers')
}

export async function createProvider(input: ProviderCreateInput): Promise<Provider> {
  return request<Provider>('/api/providers', {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export async function updateProvider(
  providerId: string,
  input: ProviderUpdateInput,
): Promise<Provider> {
  return request<Provider>(`/api/providers/${providerId}`, {
    method: 'PATCH',
    body: JSON.stringify(input),
  })
}

export async function deleteProvider(providerId: string): Promise<void> {
  return request<void>(`/api/providers/${providerId}`, { method: 'DELETE' })
}

export async function testProvider(providerId: string): Promise<ProviderTestResult> {
  return request<ProviderTestResult>(`/api/providers/${providerId}/test`, {
    method: 'POST',
  })
}

export async function listProviderModels(providerId: string): Promise<ProviderModelsResult> {
  return request<ProviderModelsResult>(`/api/providers/${providerId}/models`)
}

export async function listProviderUsage(
  providerId: string,
  limit = 20,
): Promise<ProviderUsage[]> {
  return request<ProviderUsage[]>(`/api/providers/${providerId}/usage?limit=${limit}`)
}

export async function getProviderCapabilities(
  providerId: string,
): Promise<ProviderCapabilities> {
  return request<ProviderCapabilities>(`/api/providers/${providerId}/capabilities`)
}

export async function probeProviderCapabilities(
  providerId: string,
): Promise<ProviderCapabilities> {
  return request<ProviderCapabilities>(`/api/providers/${providerId}/capabilities/probe`, {
    method: 'POST',
  })
}

export async function getProviderRecentUsage(
  providerId: string,
  hours = 24,
  limit = 20,
): Promise<ProviderUsage[]> {
  return request<ProviderUsage[]>(
    `/api/providers/${providerId}/usage/recent?hours=${hours}&limit=${limit}`,
  )
}

export async function getProviderSecurityStatus(): Promise<ProviderSecurityStatus> {
  return request<ProviderSecurityStatus>('/api/providers/security')
}

export type ModelPricePreset = {
  id: string
  provider: string
  model: string
  match: string[]
  input: number
  output: number
  currency: string
}

export type ModelPricePresetsResponse = {
  presets: ModelPricePreset[]
  matched: ModelPricePreset | null
}

export async function listModelPricePresets(
  model?: string,
): Promise<ModelPricePresetsResponse> {
  const query = model ? `?model=${encodeURIComponent(model)}` : ''
  return request<ModelPricePresetsResponse>(`/api/providers/model-price-presets${query}`)
}

export async function getProviderUsageSummary(
  providerId: string,
  days = 7,
): Promise<ProviderUsageSummary> {
  return request<ProviderUsageSummary>(
    `/api/providers/${providerId}/usage/summary?days=${days}`,
  )
}

export async function clearProviderCredentials(): Promise<{ cleared: number }> {
  return request<{ cleared: number }>('/api/providers/credentials?confirm=true', {
    method: 'DELETE',
  })
}
