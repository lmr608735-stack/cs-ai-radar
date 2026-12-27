import { useEffect, useState } from 'react'
import {
  AlertTriangle,
  ArrowUpRight,
  CalendarClock,
  CheckCircle2,
  Compass,
  PenLine,
  Plus,
  Trash2,
  X,
} from 'lucide-react'
import { createPrediction, deletePrediction, updatePrediction } from '../api'
import {
  SOURCE_META,
  STAGE_META,
  type Prediction,
  type PredictionStats,
  type PredictionStatus,
  type RadarItem,
  type SourceName,
} from '../types'

interface PredictionPanelProps {
  anomalies: RadarItem[]
  predictions: Prediction[]
  stats: PredictionStats | null
  draftItem: RadarItem | null
  onClearDraft: () => void
  onChanged: () => void
}

const TIMEFRAMES = ['2周', '1个月', '3个月', '6个月', '1年']

const STATUS_META: Record<PredictionStatus, { label: string; cls: string }> = {
  open: { label: '观察中', cls: 'border-cyan-400/30 bg-cyan-400/10 text-cyan-200' },
  hit: { label: '命中', cls: 'border-emerald-400/35 bg-emerald-400/15 text-emerald-200' },
  partial: { label: '部分命中', cls: 'border-amber-400/35 bg-amber-400/15 text-amber-200' },
  miss: { label: '落空', cls: 'border-rose-400/35 bg-rose-400/15 text-rose-200' },
}

function daysUntil(dateStr: string): number {
  const target = new Date(`${dateStr}T00:00:00Z`).getTime()
  if (Number.isNaN(target)) return 0
  return Math.ceil((target - Date.now()) / 86400000)
}

export function PredictionPanel({
  anomalies,
  predictions,
  stats,
  draftItem,
  onClearDraft,
  onChanged,
}: PredictionPanelProps) {
  const [composerOpen, setComposerOpen] = useState(false)
  const [title, setTitle] = useState('')
  const [thesis, setThesis] = useState('')
  const [timeframe, setTimeframe] = useState('3个月')
  const [confidence, setConfidence] = useState(70)
  const [linkedItem, setLinkedItem] = useState<RadarItem | null>(null)
  const [submitting, setSubmitting] = useState(false)

  const [reviewingId, setReviewingId] = useState<number | null>(null)
  const [reviewStatus, setReviewStatus] = useState<PredictionStatus>('hit')
  const [reviewNotes, setReviewNotes] = useState('')

  useEffect(() => {
    if (draftItem) {
      setLinkedItem(draftItem)
      setTitle(`关于「${draftItem.title.slice(0, 42)}」的趋势判断`)
      setThesis('')
      setComposerOpen(true)
    }
  }, [draftItem])

  const openFromSignal = (item: RadarItem) => {
    setLinkedItem(item)
    setTitle(`关于「${item.title.slice(0, 42)}」的趋势判断`)
    setThesis('')
    setComposerOpen(true)
  }

  const closeComposer = () => {
    setComposerOpen(false)
    setLinkedItem(null)
    setTitle('')
    setThesis('')
    onClearDraft()
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!title.trim() || !thesis.trim()) return
    setSubmitting(true)
    try {
      await createPrediction({
        title: title.trim(),
        thesis: thesis.trim(),
        timeframe,
        confidence,
        linked_item_id: linkedItem?.id ?? null,
        linked_item_title: linkedItem?.title ?? '',
        linked_item_url: linkedItem?.url ?? '',
        signal_reason: linkedItem?.anomaly_reason ?? '',
      })
      closeComposer()
      onChanged()
    } finally {
      setSubmitting(false)
    }
  }

  const handleSaveReview = async (predId: number) => {
    await updatePrediction(predId, { status: reviewStatus, review_notes: reviewNotes.trim() })
    setReviewingId(null)
    setReviewNotes('')
    onChanged()
  }

  const handleDelete = async (predId: number) => {
    await deletePrediction(predId)
    onChanged()
  }

  return (
    <section id="prediction-journal" className="grid grid-cols-1 gap-4 lg:grid-cols-12">
      {/* Left: Weekly Anomalies Spotlight */}
      <div className="panel-surface flex flex-col justify-between rounded-2xl p-5 lg:col-span-5">
        <div>
          <div className="mb-3.5 flex items-center justify-between gap-2">
            <div>
              <h2 className="font-display flex items-center gap-1.5 text-sm font-semibold text-white">
                <AlertTriangle className="h-4 w-4 text-amber-400" />
                本周反常信号推荐
              </h2>
              <p className="text-[11px] text-slate-400">
                跨「开源高复用 / 闭源定价 / 上游论文」自动挑出最值得下注判断的异常信号
              </p>
            </div>
          </div>

          <div className="space-y-2.5">
            {anomalies.length === 0 ? (
              <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-6 text-center text-xs text-slate-500">
                等待实时数据计算反常度…
              </div>
            ) : (
              anomalies.slice(0, 3).map((item) => {
                const src = SOURCE_META[item.source as SourceName]
                const stage = STAGE_META[item.signal_stage]
                return (
                  <div
                    key={item.id}
                    className="rounded-xl border border-white/[0.07] bg-white/[0.025] p-3.5 transition hover:border-amber-400/35 hover:bg-white/[0.04]"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className={`rounded border px-1.5 py-0.5 text-[10px] font-medium ${stage.badgeClass}`}>
                          {stage.label}
                        </span>
                        <span className={`rounded border px-1.5 py-0.5 text-[10px] font-medium ${src?.badgeClass ?? ''}`}>
                          {src?.short ?? item.source}
                        </span>
                      </div>
                      <span className="font-mono-num text-[11px] font-semibold text-amber-300">
                        反常 {item.anomaly_score.toFixed(0)}
                      </span>
                    </div>

                    <a
                      href={item.url}
                      target="_blank"
                      rel="noreferrer"
                      className="mt-2 inline-flex items-start gap-1 text-xs font-semibold text-slate-100 hover:text-cyan-300"
                    >
                      <span className="line-clamp-2">{item.title}</span>
                      <ArrowUpRight className="mt-0.5 h-3.5 w-3.5 shrink-0 opacity-50" />
                    </a>

                    {item.anomaly_reason && (
                      <p className="mt-1 text-[11px] text-amber-200/85">
                        {item.anomaly_reason}
                      </p>
                    )}

                    <div className="mt-2.5 flex items-center justify-between">
                      <span className="font-mono-num text-[10px] text-slate-500">
                        复用 {item.reuse_score.toFixed(0)} · 动量 {item.velocity_score.toFixed(0)}
                      </span>
                      <button
                        type="button"
                        onClick={() => openFromSignal(item)}
                        className="inline-flex cursor-pointer items-center gap-1 rounded-lg border border-cyan-400/35 bg-cyan-400/12 px-2.5 py-1 text-[11px] font-medium text-cyan-200 transition hover:bg-cyan-400/22"
                      >
                        <PenLine className="h-3 w-3" />
                        基于此写预测
                      </button>
                    </div>
                  </div>
                )
              })
            )}
          </div>
        </div>
      </div>

      {/* Right: Prediction & Review Journal */}
      <div className="panel-surface flex flex-col justify-between rounded-2xl p-5 lg:col-span-7">
        <div>
          <div className="mb-3.5 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-display flex items-center gap-1.5 text-sm font-semibold text-white">
                <Compass className="h-4 w-4 text-cyan-400" />
                判断与复盘本（Prediction Journal）
              </h2>
              <p className="text-[11px] text-slate-400">
                每周挑 1–2 个反常信号写下带时间窗的可验证预测，到期强制复盘校准直觉
              </p>
            </div>

            <div className="flex items-center gap-2">
              {stats && (
                <div className="hidden items-center gap-2 rounded-lg border border-white/[0.07] bg-white/[0.025] px-2.5 py-1 font-mono-num text-[11px] text-slate-300 sm:flex">
                  <span>观察 {stats.open}</span>
                  <span className="text-slate-600">·</span>
                  <span>
                    命中率{' '}
                    <strong className="text-emerald-300">
                      {stats.hit_rate !== null ? `${stats.hit_rate}%` : '--'}
                    </strong>
                  </span>
                </div>
              )}
              <button
                type="button"
                onClick={() => {
                  setLinkedItem(null)
                  setComposerOpen((v) => !v)
                }}
                className="inline-flex cursor-pointer items-center gap-1 rounded-xl border border-cyan-400/40 bg-cyan-400/15 px-3 py-1.5 text-xs font-semibold text-cyan-200 transition hover:bg-cyan-400/25"
              >
                <Plus className="h-3.5 w-3.5" />
                新建判断
              </button>
            </div>
          </div>

          {/* Inline Composer */}
          {composerOpen && (
            <form
              onSubmit={handleSubmit}
              className="mb-4 space-y-3 rounded-xl border border-cyan-400/30 bg-[#080D18]/95 p-4"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-cyan-200">
                  写一条带时间窗的判断
                </span>
                <button
                  type="button"
                  onClick={closeComposer}
                  className="cursor-pointer text-slate-500 hover:text-slate-200"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>

              {linkedItem && (
                <div className="rounded-lg border border-white/[0.08] bg-white/[0.03] px-3 py-1.5 text-[11px] text-slate-300">
                  关联信号：<span className="font-medium text-white">{linkedItem.title}</span>
                  {linkedItem.anomaly_reason && (
                    <span className="ml-2 text-amber-300">({linkedItem.anomaly_reason})</span>
                  )}
                </div>
              )}

              <input
                type="text"
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="一句话标题，例如：MCP 将在 3 个月内成为主流 Agent IDE 默认工具协议"
                className="w-full rounded-lg border border-white/10 bg-[#050810] px-3 py-2 text-xs text-slate-100 placeholder-slate-500 outline-none focus:border-cyan-400/60"
              />

              <textarea
                required
                rows={3}
                value={thesis}
                onChange={(e) => setThesis(e.target.value)}
                placeholder="写下你的核心逻辑与可验证判据（什么证据出现算命中？什么情况算证伪？）"
                className="w-full rounded-lg border border-white/10 bg-[#050810] px-3 py-2 text-xs text-slate-100 placeholder-slate-500 outline-none focus:border-cyan-400/60"
              />

              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-[11px] text-slate-400">验证时间窗：</span>
                  {TIMEFRAMES.map((tf) => (
                    <button
                      key={tf}
                      type="button"
                      onClick={() => setTimeframe(tf)}
                      className={`cursor-pointer rounded-md px-2 py-1 text-[11px] font-medium transition ${
                        timeframe === tf
                          ? 'bg-cyan-400/20 text-cyan-200 ring-1 ring-cyan-400/40'
                          : 'bg-white/[0.04] text-slate-400 hover:text-slate-200'
                      }`}
                    >
                      {tf}
                    </button>
                  ))}
                </div>

                <div className="flex items-center gap-2 text-[11px] text-slate-300">
                  <span>置信度</span>
                  <input
                    type="range"
                    min={10}
                    max={95}
                    step={5}
                    value={confidence}
                    onChange={(e) => setConfidence(Number(e.target.value))}
                    className="w-20 accent-cyan-400"
                  />
                  <span className="font-mono-num w-8 font-bold text-cyan-300">{confidence}%</span>
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-1">
                <button
                  type="button"
                  onClick={closeComposer}
                  className="cursor-pointer rounded-lg border border-white/10 px-3 py-1.5 text-xs text-slate-400 hover:text-slate-200"
                >
                  取消
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="cursor-pointer rounded-lg bg-cyan-400 px-4 py-1.5 text-xs font-semibold text-slate-950 transition hover:brightness-110 disabled:opacity-60"
                >
                  {submitting ? '保存中…' : '记录这条预测'}
                </button>
              </div>
            </form>
          )}

          {/* Predictions List */}
          {predictions.length === 0 ? (
            <div className="flex h-[240px] flex-col items-center justify-center rounded-xl border border-dashed border-white/10 bg-white/[0.015] p-6 text-center">
              <Compass className="mb-2 h-6 w-6 text-slate-600" />
              <p className="text-xs font-medium text-slate-300">还没有记录任何预测判断</p>
              <p className="mt-1 max-w-sm text-[11px] text-slate-500">
                点击左侧反常信号的「基于此写预测」，或任意信号卡片上的「写预测」，把被动囤链接变成主动复盘。
              </p>
            </div>
          ) : (
            <div className="max-h-[360px] space-y-2.5 overflow-y-auto pr-1">
              {predictions.map((pred) => {
                const st = STATUS_META[pred.status]
                const remaining = daysUntil(pred.due_date)
                const isDue = pred.status === 'open' && remaining <= 0
                return (
                  <div
                    key={pred.id}
                    className="rounded-xl border border-white/[0.07] bg-white/[0.025] p-3.5"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold ${st.cls}`}>
                            {st.label}
                          </span>
                          <span className="font-mono-num inline-flex items-center gap-1 text-[10px] text-slate-400">
                            <CalendarClock className="h-3 w-3" />
                            {pred.timeframe} · 截止 {pred.due_date}
                            {pred.status === 'open' && (
                              <strong className={isDue ? 'text-rose-300' : 'text-cyan-300'}>
                                {isDue ? '（已到期，请复盘）' : `（剩 ${remaining} 天）`}
                              </strong>
                            )}
                          </span>
                          <span className="font-mono-num text-[10px] text-slate-500">
                            置信 {pred.confidence}%
                          </span>
                        </div>
                        <h3 className="mt-1.5 text-xs font-semibold text-slate-100">
                          {pred.title}
                        </h3>
                        <p className="mt-1 text-xs leading-relaxed text-slate-300/90">
                          {pred.thesis}
                        </p>
                        {pred.linked_item_title && (
                          <a
                            href={pred.linked_item_url || '#'}
                            target="_blank"
                            rel="noreferrer"
                            className="mt-1.5 inline-flex items-center gap-1 text-[11px] text-cyan-400 hover:underline"
                          >
                            关联信号：{pred.linked_item_title}
                            <ArrowUpRight className="h-3 w-3" />
                          </a>
                        )}
                        {pred.review_notes && (
                          <div className="mt-2 rounded-lg border border-emerald-400/20 bg-emerald-400/[0.06] px-2.5 py-1.5 text-[11px] text-emerald-200">
                            复盘结论：{pred.review_notes}
                          </div>
                        )}
                      </div>

                      <div className="flex shrink-0 items-center gap-1">
                        <button
                          type="button"
                          onClick={() => {
                            setReviewingId(reviewingId === pred.id ? null : pred.id)
                            setReviewStatus(pred.status === 'open' ? 'hit' : pred.status)
                            setReviewNotes(pred.review_notes || '')
                          }}
                          title="复盘结算"
                          className="cursor-pointer rounded-lg border border-white/10 bg-white/[0.03] px-2 py-1 text-[11px] text-slate-300 hover:border-cyan-400/40 hover:text-cyan-200"
                        >
                          <CheckCircle2 className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleDelete(pred.id)}
                          title="删除"
                          className="cursor-pointer rounded-lg border border-white/10 bg-white/[0.03] p-1 text-slate-500 hover:border-rose-400/40 hover:text-rose-300"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>

                    {reviewingId === pred.id && (
                      <div className="mt-3 space-y-2 border-t border-white/[0.07] pt-3">
                        <div className="flex flex-wrap items-center gap-1.5">
                          {(['hit', 'partial', 'miss', 'open'] as PredictionStatus[]).map((s) => (
                            <button
                              key={s}
                              type="button"
                              onClick={() => setReviewStatus(s)}
                              className={`cursor-pointer rounded-md border px-2 py-0.5 text-[11px] font-medium ${
                                reviewStatus === s
                                  ? STATUS_META[s].cls
                                  : 'border-white/10 text-slate-400'
                              }`}
                            >
                              {STATUS_META[s].label}
                            </button>
                          ))}
                        </div>
                        <input
                          type="text"
                          value={reviewNotes}
                          onChange={(e) => setReviewNotes(e.target.value)}
                          placeholder="写下复盘结论：为什么判断对了/错了？下次看什么领先指标？"
                          className="w-full rounded-lg border border-white/10 bg-[#050810] px-2.5 py-1.5 text-xs text-slate-100 outline-none focus:border-cyan-400/50"
                        />
                        <div className="flex justify-end gap-2">
                          <button
                            type="button"
                            onClick={() => setReviewingId(null)}
                            className="cursor-pointer text-[11px] text-slate-500 hover:text-slate-300"
                          >
                            取消
                          </button>
                          <button
                            type="button"
                            onClick={() => void handleSaveReview(pred.id)}
                            className="cursor-pointer rounded-md bg-emerald-400 px-3 py-1 text-[11px] font-semibold text-slate-950"
                          >
                            保存复盘
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          )}
        </div>
      </div>
    </section>
  )
}
