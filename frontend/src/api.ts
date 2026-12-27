import type {
  AnomaliesResponse,
  HealthResponse,
  HotspotsResponse,
  ItemsResponse,
  Prediction,
  PredictionStatus,
  PredictionsResponse,
  RadarBrief,
} from './types'

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(url, init)
  if (!resp.ok) {
    throw new Error(`HTTP ${resp.status} for ${url}`)
  }
  return resp.json() as Promise<T>
}

export function fetchHealth(): Promise<HealthResponse> {
  return fetchJson<HealthResponse>('/api/health')
}

export function fetchHotspots(): Promise<HotspotsResponse> {
  return fetchJson<HotspotsResponse>('/api/hotspots')
}

export function fetchBrief(): Promise<RadarBrief> {
  return fetchJson<RadarBrief>('/api/brief')
}

export function fetchAnomalies(limit = 4): Promise<AnomaliesResponse> {
  return fetchJson<AnomaliesResponse>(`/api/anomalies?limit=${limit}`)
}

export function fetchPredictions(): Promise<PredictionsResponse> {
  return fetchJson<PredictionsResponse>('/api/predictions')
}

export interface CreatePredictionInput {
  title: string
  thesis: string
  timeframe: string
  confidence: number
  linked_item_id?: string | null
  linked_item_title?: string
  linked_item_url?: string
  signal_reason?: string
}

export function createPrediction(payload: CreatePredictionInput): Promise<Prediction> {
  return fetchJson<Prediction>('/api/predictions', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export function updatePrediction(
  id: number,
  payload: { status?: PredictionStatus; review_notes?: string; confidence?: number },
): Promise<Prediction> {
  return fetchJson<Prediction>(`/api/predictions/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export function deletePrediction(id: number): Promise<{ deleted: boolean; id: number }> {
  return fetchJson<{ deleted: boolean; id: number }>(`/api/predictions/${id}`, {
    method: 'DELETE',
  })
}

export type SortKey = 'radar_score' | 'reuse_score' | 'velocity_score' | 'anomaly_score' | 'published_at'

export interface ItemFilters {
  source: string
  domain: string
  stage: string
  tag: string
  q: string
  sort: SortKey
  limit?: number
  offset?: number
}

export function fetchItems(filters: ItemFilters): Promise<ItemsResponse> {
  const params = new URLSearchParams()
  if (filters.source && filters.source !== 'all') params.set('source', filters.source)
  if (filters.domain && filters.domain !== 'all') params.set('domain', filters.domain)
  if (filters.stage && filters.stage !== 'all') params.set('stage', filters.stage)
  if (filters.tag) params.set('tag', filters.tag)
  if (filters.q.trim()) params.set('q', filters.q.trim())
  params.set('sort', filters.sort)
  params.set('limit', String(filters.limit ?? 60))
  params.set('offset', String(filters.offset ?? 0))
  return fetchJson<ItemsResponse>(`/api/items?${params.toString()}`)
}

export function triggerRefresh(sync = false): Promise<Record<string, unknown>> {
  return fetchJson<Record<string, unknown>>(`/api/refresh?sync=${sync ? 'true' : 'false'}`, {
    method: 'POST',
  })
}
