import { RefreshCw } from 'lucide-react'
import { SOURCE_META, formatRelativeTime, type HealthResponse, type SourceName } from '../types'

interface HeaderProps {
  health: HealthResponse | null
  sseConnected: boolean
  isRefreshing: boolean
  activeSource: string
  onSelectSource: (source: string) => void
  onRefresh: () => void
}

const ALL_SOURCES: SourceName[] = ['github', 'labs', 'hackernews', 'arxiv', 'huggingface']

export function Header({
  health,
  sseConnected,
  isRefreshing,
  activeSource,
  onSelectSource,
  onRefresh,
}: HeaderProps) {
  const runBySource = new Map((health?.sources ?? []).map((r) => [r.source, r]))

  return (
    <header className="sticky top-0 z-40 border-b border-white/[0.07] bg-[#05070B]/80 backdrop-blur-xl">
      <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 py-3 sm:px-6 lg:flex-row lg:items-center lg:justify-between">
        {/* Brand mark */}
        <div className="flex items-center gap-3.5">
          <div className="relative flex h-9 w-9 items-center justify-center rounded-xl border border-cyan-400/30 bg-cyan-400/10 shadow-[0_0_24px_rgba(56,189,248,0.2)]">
            <svg viewBox="0 0 24 24" className="h-5 w-5 text-cyan-300" fill="none">
              <circle cx="12" cy="12" r="9" stroke="currentColor" strokeOpacity="0.3" strokeWidth="1.5" />
              <circle cx="12" cy="12" r="5" stroke="currentColor" strokeOpacity="0.5" strokeWidth="1.5" />
              <path
                d="M12 12 L18.5 5.5"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                className={isRefreshing ? 'origin-center animate-spin' : ''}
              />
              <circle cx="12" cy="12" r="1.8" fill="currentColor" />
            </svg>
          </div>

          <div>
            <div className="flex items-center gap-2.5">
              <h1 className="font-display text-base font-bold tracking-tight text-white">
                CS·AI <span className="text-cyan-400">RADAR</span>
              </h1>
              <span className="hidden h-3.5 w-px bg-white/15 sm:inline-block" />
              <span className="hidden text-xs text-slate-400 sm:inline">
                开源技术情报指挥舱
              </span>
              <span
                className={`inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10px] font-medium ${
                  sseConnected
                    ? 'border-emerald-400/30 bg-emerald-400/10 text-emerald-300'
                    : 'border-white/10 bg-white/5 text-slate-400'
                }`}
              >
                <span
                  className={`h-1.5 w-1.5 rounded-full ${
                    sseConnected ? 'animate-pulse bg-emerald-400' : 'bg-slate-500'
                  }`}
                />
                {sseConnected ? 'LIVE' : 'SYNC'}
              </span>
            </div>
            <p className="font-mono-num text-[11px] text-slate-500">
              {health?.total_items ?? 0} SIGNALS TRACKED
              {health?.last_sync_at ? ` · LAST SCAN ${formatRelativeTime(health.last_sync_at)}` : ''}
            </p>
          </div>
        </div>

        {/* Source telemetry strip + Scan button */}
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex flex-wrap items-center gap-1 rounded-xl border border-white/[0.07] bg-white/[0.025] p-1">
            {ALL_SOURCES.map((source) => {
              const meta = SOURCE_META[source]
              const run = runBySource.get(source)
              const isOk = run?.status === 'ok'
              const isDegraded = run?.status === 'degraded' || run?.status === 'error'
              const isSelected = activeSource === source
              return (
                <button
                  key={source}
                  type="button"
                  onClick={() => onSelectSource(isSelected ? 'all' : source)}
                  title={
                    run
                      ? `${meta.label}: ${run.status} (${run.items_fetched} 条, ${run.duration_ms}ms)${
                          run.error ? `\n${run.error}` : ''
                        }`
                      : `${meta.label}: 等待采集`
                  }
                  className={`inline-flex cursor-pointer items-center gap-1.5 rounded-lg px-2.5 py-1 text-[11px] font-medium transition ${
                    isSelected
                      ? 'bg-white/12 text-white shadow-inner'
                      : 'text-slate-300 hover:bg-white/[0.06]'
                  }`}
                >
                  <span
                    className={`h-1.5 w-1.5 rounded-full ${
                      isOk ? 'bg-emerald-400' : isDegraded ? 'bg-amber-400' : 'bg-slate-500'
                    }`}
                  />
                  <span>{meta.short}</span>
                  {run && (
                    <span className="font-mono-num text-[10px] text-slate-400">
                      {isOk ? run.items_fetched : '降级'}
                    </span>
                  )}
                </button>
              )
            })}
          </div>

          <button
            type="button"
            onClick={onRefresh}
            disabled={isRefreshing}
            className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl bg-gradient-to-r from-cyan-400 to-sky-500 px-3.5 py-2 text-xs font-semibold text-slate-950 shadow-[0_0_24px_-4px_rgba(56,189,248,0.65)] transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isRefreshing ? 'animate-spin' : ''}`} />
            {isRefreshing ? '扫描中…' : '立即扫描'}
          </button>
        </div>
      </div>
    </header>
  )
}
