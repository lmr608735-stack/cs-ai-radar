export type SourceName = 'github' | 'hackernews' | 'arxiv' | 'huggingface' | 'labs'
export type SignalStage = 'upstream' | 'opensource' | 'closed_lab'
export type PredictionStatus = 'open' | 'hit' | 'partial' | 'miss'

export interface RadarItem {
  id: string
  source: SourceName
  external_id: string
  title: string
  url: string
  description: string
  author: string
  language: string | null
  published_at: string
  fetched_at: string
  raw_metrics: Record<string, number>
  tags: string[]
  domain: string
  radar_score: number
  velocity_score: number
  reuse_score: number
  anomaly_score: number
  signal_stage: SignalStage
  anomaly_reason: string
  extra: Record<string, unknown>
}

export interface SourceRun {
  source: string
  status: 'ok' | 'degraded' | 'error'
  items_fetched: number
  duration_ms: number
  error?: string | null
  ran_at: string
}

export interface HealthResponse {
  status: string
  is_refreshing: boolean
  total_items: number
  last_sync_at: string | null
  refresh_interval_seconds: number
  sources: SourceRun[]
}

export interface DomainStat {
  domain: string
  count: number
  avg_score: number
  max_score: number
  top_item_title: string
  top_item_url: string
  top_tags: string[]
}

export interface HotspotTopic {
  tag: string
  count: number
  avg_score: number
  momentum_score: number
  sources: string[]
  cross_platform: boolean
}

export interface HotspotsResponse {
  generated_at: string
  total_items: number
  domains: DomainStat[]
  topics: HotspotTopic[]
  resonant_topics: HotspotTopic[]
  fastest_rising: RadarItem[]
}

export interface ItemsResponse {
  items: RadarItem[]
  total: number
  limit: number
  offset: number
}

export interface RadarBrief {
  generated_at: string
  mode: 'heuristic' | 'llm'
  headline: string
  summary: string
  highlights: string[]
}

export interface AnomaliesResponse {
  generated_at: string
  items: RadarItem[]
}

export interface Prediction {
  id: number
  title: string
  thesis: string
  timeframe: string
  due_date: string
  confidence: number
  status: PredictionStatus
  review_notes: string
  linked_item_id: string | null
  linked_item_title: string
  linked_item_url: string
  signal_reason: string
  created_at: string
  reviewed_at: string | null
}

export interface PredictionStats {
  total: number
  open: number
  reviewed: number
  hit: number
  partial: number
  miss: number
  hit_rate: number | null
  due_count: number
}

export interface PredictionsResponse {
  items: Prediction[]
  stats: PredictionStats
}

export const SOURCE_META: Record<
  SourceName,
  { label: string; short: string; badgeClass: string; dotClass: string }
> = {
  github: {
    label: 'GitHub',
    short: 'GH',
    badgeClass: 'bg-sky-500/15 text-sky-300 border-sky-500/30',
    dotClass: 'bg-sky-400',
  },
  labs: {
    label: '闭源 / 定价',
    short: 'Labs',
    badgeClass: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
    dotClass: 'bg-rose-400',
  },
  hackernews: {
    label: 'Hacker News',
    short: 'HN',
    badgeClass: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    dotClass: 'bg-amber-400',
  },
  arxiv: {
    label: 'arXiv',
    short: 'arXiv',
    badgeClass: 'bg-violet-500/15 text-violet-300 border-violet-500/30',
    dotClass: 'bg-violet-400',
  },
  huggingface: {
    label: 'Hugging Face',
    short: 'HF',
    badgeClass: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    dotClass: 'bg-emerald-400',
  },
}

export const STAGE_META: Record<SignalStage, { label: string; badgeClass: string }> = {
  upstream: {
    label: '上游论文/评测',
    badgeClass: 'border-violet-400/30 bg-violet-400/10 text-violet-200',
  },
  opensource: {
    label: '开源生态/复用',
    badgeClass: 'border-sky-400/30 bg-sky-400/10 text-sky-200',
  },
  closed_lab: {
    label: '闭源实验室/定价',
    badgeClass: 'border-rose-400/30 bg-rose-400/10 text-rose-200',
  },
}

export function formatRelativeTime(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  const diffSec = Math.max(0, Math.floor((Date.now() - date.getTime()) / 1000))
  if (diffSec < 60) return '刚刚'
  const diffMin = Math.floor(diffSec / 60)
  if (diffMin < 60) return `${diffMin}分钟前`
  const diffHr = Math.floor(diffMin / 60)
  if (diffHr < 24) return `${diffHr}小时前`
  const diffDay = Math.floor(diffHr / 24)
  if (diffDay < 30) return `${diffDay}天前`
  return date.toLocaleDateString('zh-CN')
}

export function formatNumber(n: number | undefined): string {
  const v = Number(n ?? 0)
  if (v >= 1000) return `${(v / 1000).toFixed(1)}k`
  return String(Math.round(v))
}
