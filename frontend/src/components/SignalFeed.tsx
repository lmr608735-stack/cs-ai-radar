import { useState } from 'react'
import {
  ArrowUpRight,
  Code2,
  DollarSign,
  Flame,
  GitFork,
  LayoutGrid,
  List,
  MessageSquare,
  PenLine,
  Search,
  Star,
  ThumbsUp,
  X,
} from 'lucide-react'
import type { SortKey } from '../api'
import {
  SOURCE_META,
  STAGE_META,
  formatNumber,
  formatRelativeTime,
  type RadarItem,
  type SourceName,
} from '../types'

interface SignalFeedProps {
  items: RadarItem[]
  total: number
  loading: boolean
  source: string
  stage: string
  domain: string
  tag: string
  q: string
  sort: SortKey
  domains: string[]
  onSourceChange: (value: string) => void
  onStageChange: (value: string) => void
  onDomainChange: (value: string) => void
  onTagChange: (value: string) => void
  onSearchChange: (value: string) => void
  onSortChange: (value: SortKey) => void
  onPredictItem: (item: RadarItem) => void
}

const SOURCE_TABS: Array<{ key: string; label: string }> = [
  { key: 'all', label: '全部' },
  { key: 'github', label: 'GitHub' },
  { key: 'labs', label: '闭源/定价' },
  { key: 'hackernews', label: 'Hacker News' },
  { key: 'arxiv', label: 'arXiv' },
  { key: 'huggingface', label: 'Hugging Face' },
]

const STAGE_TABS: Array<{ key: string; label: string }> = [
  { key: 'all', label: '全层级' },
  { key: 'upstream', label: '上游论文/评测' },
  { key: 'opensource', label: '开源生态/复用' },
  { key: 'closed_lab', label: '闭源实验室/定价' },
]

function ScoreRing({ score }: { score: number }) {
  const clamped = Math.max(0, Math.min(100, score))
  const r = 15
  const c = 2 * Math.PI * r
  const offset = c - (clamped / 100) * c
  const stroke =
    clamped >= 80 ? '#38BDF8' : clamped >= 60 ? '#A78BFA' : '#64748B'

  return (
    <div className="relative flex h-10 w-10 shrink-0 items-center justify-center" title={`综合热度 ${clamped.toFixed(1)}`}>
      <svg viewBox="0 0 38 38" className="h-10 w-10 -rotate-90">
        <circle
          cx="19"
          cy="19"
          r={r}
          fill="none"
          stroke="rgba(255,255,255,0.08)"
          strokeWidth="2.6"
        />
        <circle
          cx="19"
          cy="19"
          r={r}
          fill="none"
          stroke={stroke}
          strokeWidth="2.6"
          strokeDasharray={c}
          strokeDashoffset={offset}
          strokeLinecap="round"
        />
      </svg>
      <span className="font-mono-num absolute text-[11px] font-bold text-slate-100">
        {Math.round(clamped)}
      </span>
    </div>
  )
}

function MetricRow({ item }: { item: RadarItem }) {
  const m = item.raw_metrics
  if (item.source === 'github') {
    const forkRatioPct = (Number(m.fork_ratio ?? 0) * 100).toFixed(1)
    const isInfra = Boolean(item.extra.is_infra_tool)
    const isDemo = Boolean(item.extra.is_demo_like)
    return (
      <div className="flex flex-wrap items-center gap-2.5 text-[11px] text-slate-300">
        <span className="font-mono-num inline-flex items-center gap-1 text-emerald-300" title="Fork 数与 Fork/Star 生态复用比">
          <GitFork className="h-3.5 w-3.5" />
          {formatNumber(m.forks)} ({forkRatioPct}%)
        </span>
        <span className="font-mono-num inline-flex items-center gap-1 text-amber-300">
          <Star className="h-3.5 w-3.5" />
          {formatNumber(m.stars)}
        </span>
        {isInfra && (
          <span className="rounded border border-emerald-400/30 bg-emerald-400/10 px-1.5 py-0.5 text-[10px] font-medium text-emerald-200">
            高复用基建
          </span>
        )}
        {isDemo && (
          <span className="rounded border border-amber-400/30 bg-amber-400/10 px-1.5 py-0.5 text-[10px] text-amber-300">
            Demo/合集
          </span>
        )}
        {item.language && (
          <span className="inline-flex items-center gap-1 rounded-md border border-white/[0.08] bg-white/[0.04] px-1.5 py-0.5 text-[10px] text-slate-300">
            <Code2 className="h-3 w-3 text-cyan-400" />
            {item.language}
          </span>
        )}
      </div>
    )
  }

  if (item.source === 'labs') {
    const inP = m.input_price_per_m
    const outP = m.output_price_per_m
    const ctx = Number(m.context_length ?? 0)
    const isLowCost = Boolean(item.extra.is_low_cost)
    if (item.extra.kind === 'model_pricing') {
      return (
        <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-300">
          <span className="font-mono-num inline-flex items-center gap-0.5 text-rose-300">
            <DollarSign className="h-3 w-3" />
            {inP ?? 0}/{outP ?? 0} per 1M
          </span>
          {ctx >= 1000 && (
            <span className="font-mono-num rounded border border-white/10 bg-white/[0.04] px-1.5 py-0.5 text-[10px] text-slate-300">
              {Math.round(ctx / 1000)}K ctx
            </span>
          )}
          {isLowCost && (
            <span className="rounded border border-emerald-400/30 bg-emerald-400/10 px-1.5 py-0.5 text-[10px] font-medium text-emerald-300">
              低价破局
            </span>
          )}
        </div>
      )
    }
    return (
      <div className="flex flex-wrap items-center gap-2 text-[11px] text-rose-200/90">
        <span className="rounded border border-rose-400/30 bg-rose-400/10 px-1.5 py-0.5 text-[10px] font-medium">
          官方实验室发布
        </span>
      </div>
    )
  }

  if (item.source === 'hackernews') {
    const hnUrl = typeof item.extra.hn_url === 'string' ? item.extra.hn_url : ''
    return (
      <div className="flex flex-wrap items-center gap-3 text-[11px] text-slate-300">
        <span className="font-mono-num inline-flex items-center gap-1 text-amber-300">
          <ThumbsUp className="h-3.5 w-3.5" />
          {formatNumber(m.points)} pts
        </span>
        <span className="font-mono-num inline-flex items-center gap-1 text-slate-400">
          <MessageSquare className="h-3.5 w-3.5" />
          {formatNumber(m.comments)}
        </span>
        {hnUrl && (
          <a
            href={hnUrl}
            target="_blank"
            rel="noreferrer"
            className="text-[11px] text-cyan-400 hover:text-cyan-300 hover:underline"
          >
            HN 讨论
          </a>
        )}
      </div>
    )
  }

  if (item.source === 'arxiv') {
    const cats = Array.isArray(item.extra.categories) ? (item.extra.categories as string[]) : []
    const hasCode = Boolean(item.extra.has_code)
    const isBench = Boolean(item.extra.is_benchmark)
    const pdfUrl = typeof item.extra.pdf_url === 'string' ? item.extra.pdf_url : ''
    return (
      <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-slate-300">
        {cats.slice(0, 2).map((cat) => (
          <span
            key={cat}
            className="font-mono-num rounded border border-violet-400/25 bg-violet-400/10 px-1.5 py-0.5 text-[10px] text-violet-200"
          >
            {cat}
          </span>
        ))}
        {isBench && (
          <span className="rounded border border-amber-400/30 bg-amber-400/10 px-1.5 py-0.5 text-[10px] font-medium text-amber-200">
            新评测基准
          </span>
        )}
        {hasCode && (
          <span className="rounded border border-emerald-400/30 bg-emerald-400/10 px-1.5 py-0.5 text-[10px] font-medium text-emerald-300">
            含代码
          </span>
        )}
        {pdfUrl && (
          <a
            href={pdfUrl}
            target="_blank"
            rel="noreferrer"
            className="ml-1 text-[11px] text-cyan-400 hover:text-cyan-300 hover:underline"
          >
            PDF
          </a>
        )}
      </div>
    )
  }

  return (
    <div className="flex flex-wrap items-center gap-2.5 text-[11px] text-slate-300">
      <span className="font-mono-num inline-flex items-center gap-1 text-emerald-300">
        <ThumbsUp className="h-3.5 w-3.5" />
        {formatNumber(m.upvotes)} upvotes
      </span>
      {Boolean(item.extra.is_benchmark) && (
        <span className="rounded border border-amber-400/30 bg-amber-400/10 px-1.5 py-0.5 text-[10px] font-medium text-amber-200">
          评测基准
        </span>
      )}
      {Boolean(item.extra.has_code) && (
        <span className="rounded border border-emerald-400/30 bg-emerald-400/10 px-1.5 py-0.5 text-[10px] font-medium text-emerald-300">
          附开源仓库
        </span>
      )}
    </div>
  )
}

export function SignalFeed({
  items,
  total,
  loading,
  source,
  stage,
  domain,
  tag,
  q,
  sort,
  domains,
  onSourceChange,
  onStageChange,
  onDomainChange,
  onTagChange,
  onSearchChange,
  onSortChange,
  onPredictItem,
}: SignalFeedProps) {
  const [viewMode, setViewMode] = useState<'cards' | 'table'>('cards')

  return (
    <section className="space-y-4">
      {/* Sticky Filter Command Bar */}
      <div className="panel-surface space-y-3 rounded-2xl p-4">
        {/* Row 1: Strategic Layer (Stage) + Source */}
        <div className="flex flex-wrap items-center justify-between gap-2.5">
          <div className="flex flex-wrap items-center gap-1 rounded-xl border border-white/[0.06] bg-white/[0.025] p-1">
            {STAGE_TABS.map((tab) => {
              const active = stage === tab.key
              return (
                <button
                  key={tab.key}
                  type="button"
                  onClick={() => onStageChange(tab.key)}
                  className={`cursor-pointer rounded-lg px-2.5 py-1 text-xs font-medium transition ${
                    active
                      ? 'bg-cyan-400/20 text-cyan-100 ring-1 ring-cyan-400/35'
                      : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  {tab.label}
                </button>
              )
            })}
          </div>

          <div className="flex flex-wrap items-center gap-1 rounded-xl border border-white/[0.06] bg-white/[0.025] p-1">
            {SOURCE_TABS.map((tab) => {
              const active = source === tab.key
              return (
                <button
                  key={tab.key}
                  type="button"
                  onClick={() => onSourceChange(tab.key)}
                  className={`cursor-pointer rounded-lg px-2.5 py-1 text-[11px] font-medium transition ${
                    active
                      ? 'bg-white/12 text-white shadow-sm'
                      : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  {tab.label}
                </button>
              )
            })}
          </div>
        </div>

        {/* Row 2: Search + Domain + Sort + View Mode */}
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="relative min-w-[220px] flex-1 sm:max-w-sm">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-500" />
            <input
              type="text"
              value={q}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="搜索仓库、闭源模型、论文、评测基准…"
              className="w-full rounded-xl border border-white/[0.08] bg-[#070B14] py-1.5 pl-8 pr-7 text-xs text-slate-100 placeholder-slate-500 outline-none transition focus:border-cyan-400/50"
            />
            {q && (
              <button
                type="button"
                onClick={() => onSearchChange('')}
                className="absolute right-2 top-1/2 -translate-y-1/2 cursor-pointer text-slate-500 hover:text-slate-300"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              value={domain}
              onChange={(e) => onDomainChange(e.target.value)}
              className="rounded-xl border border-white/[0.08] bg-[#070B14] px-3 py-1.5 text-xs text-slate-200 outline-none focus:border-cyan-400/50"
            >
              <option value="all">全部赛道</option>
              {domains.map((d) => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>

            <select
              value={sort}
              onChange={(e) => onSortChange(e.target.value as SortKey)}
              className="rounded-xl border border-white/[0.08] bg-[#070B14] px-3 py-1.5 text-xs text-slate-200 outline-none focus:border-cyan-400/50"
            >
              <option value="radar_score">按综合热度</option>
              <option value="reuse_score">按生态复用 (Fork/基建)</option>
              <option value="anomaly_score">按反常度 (Anomaly)</option>
              <option value="velocity_score">按飙升动量</option>
              <option value="published_at">按最新发布</option>
            </select>

            <div className="inline-flex rounded-xl border border-white/[0.08] bg-[#070B14] p-0.5">
              <button
                type="button"
                onClick={() => setViewMode('cards')}
                title="卡片视图"
                className={`cursor-pointer rounded-lg p-1.5 transition ${
                  viewMode === 'cards' ? 'bg-white/12 text-white' : 'text-slate-500 hover:text-slate-300'
                }`}
              >
                <LayoutGrid className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setViewMode('table')}
                title="终端列表视图"
                className={`cursor-pointer rounded-lg p-1.5 transition ${
                  viewMode === 'table' ? 'bg-white/12 text-white' : 'text-slate-500 hover:text-slate-300'
                }`}
              >
                <List className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        </div>

        {/* Active filter pills + count */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-white/[0.06] pt-2.5 text-[11px]">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="font-mono-num text-slate-400">
              MATCHED <strong className="text-slate-100">{total}</strong> SIGNALS
            </span>
            {stage !== 'all' && (
              <button
                type="button"
                onClick={() => onStageChange('all')}
                className="inline-flex cursor-pointer items-center gap-1 rounded-full border border-cyan-400/35 bg-cyan-400/12 px-2 py-0.5 text-[11px] text-cyan-200"
              >
                层级: {STAGE_META[stage as keyof typeof STAGE_META]?.label ?? stage}
                <X className="h-3 w-3" />
              </button>
            )}
            {domain !== 'all' && (
              <button
                type="button"
                onClick={() => onDomainChange('all')}
                className="inline-flex cursor-pointer items-center gap-1 rounded-full border border-violet-400/35 bg-violet-400/12 px-2 py-0.5 text-[11px] text-violet-200"
              >
                赛道: {domain}
                <X className="h-3 w-3" />
              </button>
            )}
            {tag && (
              <button
                type="button"
                onClick={() => onTagChange('')}
                className="inline-flex cursor-pointer items-center gap-1 rounded-full border border-cyan-400/35 bg-cyan-400/12 px-2 py-0.5 text-[11px] text-cyan-200"
              >
                #{tag}
                <X className="h-3 w-3" />
              </button>
            )}
          </div>
          <span className="hidden text-slate-500 sm:inline">
            每条信号均支持一键「写预测」进入判断复盘本
          </span>
        </div>
      </div>

      {/* Loading / Empty / Data */}
      {loading && items.length === 0 ? (
        <div className="grid grid-cols-1 gap-3.5 md:grid-cols-2">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="panel-surface h-40 animate-pulse rounded-2xl" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <div className="panel-surface rounded-2xl p-12 text-center text-sm text-slate-400">
          当前筛选条件下暂无信号，请尝试清空关键词或点击右上角「立即扫描」。
        </div>
      ) : viewMode === 'table' ? (
        <div className="panel-surface overflow-hidden rounded-2xl">
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-white/[0.07] bg-white/[0.02] text-[10px] uppercase tracking-wider text-slate-400">
                  <th className="px-4 py-3 font-medium">热度/复用</th>
                  <th className="px-3 py-3 font-medium">来源</th>
                  <th className="px-3 py-3 font-medium">信号标题与反常提示</th>
                  <th className="px-3 py-3 font-medium">核心指标</th>
                  <th className="px-4 py-3 text-right font-medium">操作</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.05]">
                {items.map((item) => {
                  const meta = SOURCE_META[item.source as SourceName]
                  return (
                    <tr key={item.id} className="group transition hover:bg-white/[0.03]">
                      <td className="whitespace-nowrap px-4 py-3">
                        <div className="font-mono-num flex items-center gap-1.5">
                          <span className="text-sm font-bold text-cyan-300">
                            {item.radar_score.toFixed(0)}
                          </span>
                          <span className="text-[10px] text-emerald-300" title="生态复用分">
                            R{item.reuse_score.toFixed(0)}
                          </span>
                        </div>
                      </td>
                      <td className="whitespace-nowrap px-3 py-3">
                        <span
                          className={`rounded-md border px-2 py-0.5 text-[10px] font-medium ${
                            meta?.badgeClass ?? 'border-white/10 bg-white/5 text-slate-300'
                          }`}
                        >
                          {meta?.short ?? item.source}
                        </span>
                      </td>
                      <td className="max-w-md px-3 py-3">
                        <a
                          href={item.url}
                          target="_blank"
                          rel="noreferrer"
                          className="font-medium text-slate-100 hover:text-cyan-300"
                        >
                          {item.title}
                        </a>
                        {item.anomaly_reason && (
                          <div className="mt-0.5 text-[11px] text-amber-200/80">
                            {item.anomaly_reason}
                          </div>
                        )}
                      </td>
                      <td className="whitespace-nowrap px-3 py-3">
                        <MetricRow item={item} />
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right">
                        <button
                          type="button"
                          onClick={() => onPredictItem(item)}
                          className="inline-flex cursor-pointer items-center gap-1 rounded-md border border-white/10 bg-white/[0.04] px-2 py-1 text-[10px] text-slate-300 hover:border-cyan-400/40 hover:text-cyan-200"
                        >
                          <PenLine className="h-3 w-3" />
                          写预测
                        </button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-3.5 md:grid-cols-2">
          {items.map((item) => {
            const meta = SOURCE_META[item.source as SourceName]
            const isSurging = item.velocity_score >= 70
            return (
              <article
                key={item.id}
                className="panel-surface panel-surface-hover group flex flex-col justify-between gap-3 rounded-2xl p-4"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0 flex-1 space-y-2">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span
                        className={`rounded-md border px-2 py-0.5 text-[10px] font-semibold tracking-wide ${
                          meta?.badgeClass ?? 'border-white/10 bg-white/5 text-slate-300'
                        }`}
                      >
                        {meta?.label ?? item.source}
                      </span>
                      <span className="rounded-md border border-white/[0.07] bg-white/[0.03] px-2 py-0.5 text-[10px] text-slate-300">
                        {item.domain}
                      </span>
                      {isSurging && (
                        <span className="inline-flex items-center gap-0.5 rounded-md border border-amber-400/30 bg-amber-400/10 px-1.5 py-0.5 text-[10px] font-medium text-amber-300">
                          <Flame className="h-2.5 w-2.5" />
                          飙升
                        </span>
                      )}
                      <span className="font-mono-num text-[10px] text-slate-500">
                        {formatRelativeTime(item.published_at)}
                      </span>
                    </div>

                    <a
                      href={item.url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-start gap-1 text-[14px] font-semibold leading-snug text-slate-100 transition group-hover:text-cyan-300"
                    >
                      <span>{item.title}</span>
                      <ArrowUpRight className="mt-0.5 h-3.5 w-3.5 shrink-0 opacity-40 transition group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:opacity-100" />
                    </a>

                    {item.anomaly_reason && (
                      <p className="text-[11px] font-medium text-amber-200/85">
                        {item.anomaly_reason}
                      </p>
                    )}

                    {item.description && (
                      <p className="line-clamp-2 text-xs leading-relaxed text-slate-400">
                        {item.description}
                      </p>
                    )}
                  </div>

                  <ScoreRing score={item.radar_score} />
                </div>

                <div className="space-y-2 border-t border-white/[0.06] pt-2.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <MetricRow item={item} />
                    <div className="flex items-center gap-2">
                      <span className="font-mono-num text-[10px] text-emerald-300/80" title="生态复用评分">
                        复用 {item.reuse_score.toFixed(0)}
                      </span>
                      <button
                        type="button"
                        onClick={() => onPredictItem(item)}
                        className="inline-flex cursor-pointer items-center gap-1 rounded-md border border-white/10 bg-white/[0.04] px-2 py-0.5 text-[10px] font-medium text-slate-300 transition hover:border-cyan-400/40 hover:bg-cyan-400/12 hover:text-cyan-200"
                      >
                        <PenLine className="h-2.5 w-2.5" />
                        写预测
                      </button>
                    </div>
                  </div>

                  {item.tags.length > 0 && (
                    <div className="flex flex-wrap gap-1">
                      {item.tags.slice(0, 5).map((t) => (
                        <button
                          key={t}
                          type="button"
                          onClick={() => onTagChange(tag.toLowerCase() === t.toLowerCase() ? '' : t)}
                          className={`cursor-pointer rounded-md px-1.5 py-0.5 text-[10px] transition ${
                            tag.toLowerCase() === t.toLowerCase()
                              ? 'bg-cyan-400/20 text-cyan-200'
                              : 'bg-white/[0.04] text-slate-400 hover:bg-white/[0.09] hover:text-slate-100'
                          }`}
                        >
                          #{t}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </article>
            )
          })}
        </div>
      )}
    </section>
  )
}
