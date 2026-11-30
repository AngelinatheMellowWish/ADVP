import { request } from './projects'

export type RawLogEntry = {
  ts: string | null
  level: string | null
  logger: string | null
  message: string | null
}

export type RawLogResponse = {
  entries: RawLogEntry[]
  count: number
  limit: number
  session_started_at: string
}

export async function getRawLogs(limit = 200): Promise<RawLogResponse> {
  return request<RawLogResponse>(`/api/logs/raw?confirm=true&limit=${limit}`)
}
