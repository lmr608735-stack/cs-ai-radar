import { Bot, Sparkles } from 'lucide-react'
import {
  SOURCE_META,
  formatRelativeTime,
  type HealthResponse,
  type HotspotsResponse,
  type RadarBrief,
  type SourceName,
} from '../types'

interface BriefPanelProps {
  brief: RadarBrief | null
  health: HealthResponse | null
  hotspots: HotspotsResponse | null
}

const SOURCE_BAR_COLOR: Record<SourceName, string> = {
  github: 'bg-sky-400',
  labs: 'bg-rose-400',
  hackernews: 'bg-amber-400',
  arxiv: 'bg-violet-400',
  huggingface: 'bg-emerald-400',
}

export function BriefPanel({ brief, health, hotspots }: BriefPanelProps) {
  const isLlm = brief?.mode === 'llm'
  const paragraphs = (brief?.summary ?? '').split(/\n{2,}/).filter(Boolean)

  const runs = health?.sources ?? []
  const fetchedTotal = Math.max(
    1,
    runs.reduce((acc, r) => acc + (r.items_fetched || 0), 0),
  )

  const metrics = [
    {
      label: '追踪信号',
      value: String(health?.total_items ?? hotspots?.total_items ?? 0),
      accent: 'text-white',
    },
    {
      label: '活跃话题',
      value: String(hotspots?.topics.length ?? 0),
      accent: 'text-cyan-300',
    },
    {
      label: '跨平台共振',
      value: String(hotspots?.resonant_topics.length ?? 0),
      accent: 'text-violet-300',
    },
    {
      label: '榜首赛道',
      value: hotspots?.domains?.[0]?.domain.split(' ')[0] ?? '--',
      accent: 'text-emerald-300',
    },
  ]

  return (
    <div className="panel-surface relative flex h-full flex-col justify-between overflow-hidden rounded-2xl p-6">
      {/* Subtle decorative radial glow */}
      <div className="pointer-events-none absolute -right-16 -top-16 h-52 w-52 rounded-full bg-cyan-500/10 blur-3xl" />

      <div className="relative space-y-4">
        {/* Eyebrow */}
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${
                isLlm
                  ? 'border-violet-400/35 bg-violet-400/12 text-violet-200'
                  : 'border-cyan-400/30 bg-cyan-400/10 text-cyan-200'
              }`}
            >
              {isLlm ? <Bot className="h-3.5 w-3.5" /> : <Sparkles className="h-3.5 w-3.5" />}
              {isLlm ? 'LLM 情报综合' : '实时情报简报'}
            </span>
            {brief?.generated_at && (
              <span className="font-mono-num text-[11px] text-slate-500">
                UPDATED {formatRelativeTime(brief.generated_at)}
              </span>
            )}
          </div>
        </div>

        {/* Editorial Headline */}
        <h2 className="font-display bg-gradient-to-r from-white via-slate-100 to-cyan-200 bg-clip-text text-xl font-bold leading-snug tracking-tight text-transparent sm:text-2xl">
          {brief?.headline ?? '正在汇聚全球 Computer Science & AI 开源实时信号…'}
        </h2>

        {/* Summary prose */}
        {paragraphs.length > 0 && (
          <div className="space-y-2 text-[13px] leading-relaxed text-slate-300/90">
            {paragraphs.slice(0, 2).map((p, idx) => (
              <p key={idx}>{p}</p>
            ))}
          </div>
        )}

        {/* Highlights strip */}
        {brief && brief.highlights.length > 0 && (
          <div className="grid grid-cols-1 gap-2 pt-1 sm:grid-cols-2">
            {brief.highlights.slice(0, 4).map((h, idx) => (
              <div
                key={idx}
                className="flex items-start gap-2 rounded-xl border border-white/[0.06] bg-white/[0.025] px-3 py-2 text-xs text-slate-200"
              >
                <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-cyan-400" />
                <span className="line-clamp-2 leading-snug">{h}</span>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Bottom Telemetry Strip + Source Share Bar */}
      <div className="relative mt-5 space-y-3 border-t border-white/[0.07] pt-4">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {metrics.map((m) => (
            <div key={m.label}>
              <div className="text-[11px] text-slate-500">{m.label}</div>
              <div className={`font-mono-num mt-0.5 text-lg font-bold tracking-tight ${m.accent}`}>
                {m.value}
              </div>
            </div>
          ))}
        </div>

        {/* Multi-source proportion bar */}
        {runs.length > 0 && (
          <div className="space-y-1.5">
            <div className="flex h-1.5 w-full overflow-hidden rounded-full bg-white/[0.06]">
              {runs.map((r) => {
                const pct = ((r.items_fetched || 0) / fetchedTotal) * 100
                if (pct <= 0) return null
                return (
                  <div
                    key={r.source}
                    style={{ width: `${pct}%` }}
                    className={`${SOURCE_BAR_COLOR[r.source as SourceName] ?? 'bg-slate-400'} transition-all duration-500`}
                    title={`${r.source}: ${r.items_fetched} (${pct.toFixed(0)}%)`}
                  />
                )
              })}
            </div>
            <div className="flex flex-wrap items-center justify-between gap-2 text-[10px] text-slate-500">
              <div className="flex flex-wrap items-center gap-3">
                {runs.map((r) => {
                  const meta = SOURCE_META[r.source as SourceName]
                  return (
                    <span key={r.source} className="inline-flex items-center gap-1.5">
                      <span
                        className={`h-1.5 w-1.5 rounded-full ${
                          SOURCE_BAR_COLOR[r.source as SourceName] ?? 'bg-slate-500'
                        }`}
                      />
                      <span>{meta?.label ?? r.source}</span>
                      <span className="font-mono-num text-slate-400">{r.items_fetched}</span>
                    </span>
                  )
                })}
              </div>
              <span className="font-mono-num">AUTO-SYNC {Math.round((health?.refresh_interval_seconds ?? 900) / 60)}m</span>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
