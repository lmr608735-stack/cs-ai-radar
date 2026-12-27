import { useState } from 'react'
import {
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
} from 'recharts'
import { BarChart3, Flame, Layers, Radar as RadarIcon, X } from 'lucide-react'
import { SOURCE_META, type HotspotsResponse, type SourceName } from '../types'

interface AnalyticsSectionProps {
  hotspots: HotspotsResponse | null
  activeTag: string
  activeDomain: string
  onSelectTag: (tag: string) => void
  onSelectDomain: (domain: string) => void
}

const DOMAIN_SHORT: Record<string, string> = {
  'LLM & Agents': 'LLM / Agent',
  'Multimodal & Vision': '多模态 / 视觉',
  'ML Systems & Infra': 'ML Infra',
  'Systems & Distributed': '系统 / 分布式',
  'Security & Crypto': '安全 / 密码',
  'DevTools & Languages': '开发工具 / 语言',
  'Robotics & Embodied AI': '具身 / 机器人',
  'Theory & Algorithms': '理论 / 算法',
}

export function AnalyticsSection({
  hotspots,
  activeTag,
  activeDomain,
  onSelectTag,
  onSelectDomain,
}: AnalyticsSectionProps) {
  const [chartMode, setChartMode] = useState<'rank' | 'radar'>('rank')
  const domains = hotspots?.domains ?? []
  const maxCount = Math.max(1, ...domains.map((d) => d.count))
  const radarData = domains.map((d) => ({
    domain: d.domain,
    label: DOMAIN_SHORT[d.domain] ?? d.domain,
    avgScore: d.avg_score,
    density: Math.round((d.count / maxCount) * 100),
    count: d.count,
  }))

  const resonant = hotspots?.resonant_topics ?? []
  const topics = hotspots?.topics ?? []

  return (
    <section className="grid grid-cols-1 gap-4 lg:grid-cols-12">
      {/* Left: Domain Heat Distribution */}
      <div className="panel-surface flex flex-col justify-between rounded-2xl p-5 lg:col-span-5">
        <div className="mb-4 flex items-center justify-between gap-2">
          <div>
            <h2 className="font-display text-sm font-semibold text-white">八大赛道热度分布</h2>
            <p className="text-[11px] text-slate-400">点击任意赛道过滤下方实时信号</p>
          </div>
          <div className="inline-flex rounded-lg border border-white/[0.08] bg-white/[0.03] p-0.5">
            <button
              type="button"
              onClick={() => setChartMode('rank')}
              className={`inline-flex cursor-pointer items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium transition ${
                chartMode === 'rank' ? 'bg-white/12 text-white' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <BarChart3 className="h-3 w-3" />
              排行
            </button>
            <button
              type="button"
              onClick={() => setChartMode('radar')}
              className={`inline-flex cursor-pointer items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium transition ${
                chartMode === 'radar' ? 'bg-white/12 text-white' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <RadarIcon className="h-3 w-3" />
              雷达
            </button>
          </div>
        </div>

        {chartMode === 'rank' ? (
          <div className="space-y-2.5">
            {domains.map((d, idx) => {
              const isSelected = activeDomain === d.domain
              const widthPct = Math.max(4, Math.round((d.count / maxCount) * 100))
              return (
                <button
                  key={d.domain}
                  type="button"
                  onClick={() => onSelectDomain(d.domain)}
                  className={`group w-full cursor-pointer rounded-xl border px-3 py-2 text-left transition ${
                    isSelected
                      ? 'border-cyan-400/50 bg-cyan-400/10'
                      : 'border-white/[0.05] bg-white/[0.02] hover:border-white/15 hover:bg-white/[0.04]'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <div className="flex items-center gap-2 min-w-0">
                      <span className="font-mono-num text-[10px] text-slate-500">
                        0{idx + 1}
                      </span>
                      <span className="truncate font-medium text-slate-200 group-hover:text-white">
                        {DOMAIN_SHORT[d.domain] ?? d.domain}
                      </span>
                    </div>
                    <div className="flex shrink-0 items-center gap-2.5 font-mono-num text-[11px]">
                      <span className="text-slate-400">{d.count} 条</span>
                      <span className="w-10 text-right font-semibold text-cyan-300">
                        {d.avg_score.toFixed(0)}分
                      </span>
                    </div>
                  </div>
                  <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-white/[0.06]">
                    <div
                      style={{ width: `${widthPct}%` }}
                      className={`h-full rounded-full transition-all duration-500 ${
                        idx === 0
                          ? 'bg-gradient-to-r from-cyan-400 to-sky-300'
                          : idx === 1
                            ? 'bg-gradient-to-r from-violet-400 to-cyan-400'
                            : 'bg-slate-500/70 group-hover:bg-cyan-400/70'
                      }`}
                    />
                  </div>
                </button>
              )
            })}
          </div>
        ) : (
          <div className="h-[290px] w-full">
            {radarData.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <RadarChart cx="50%" cy="50%" outerRadius="70%" data={radarData}>
                  <PolarGrid stroke="rgba(148,163,184,0.14)" />
                  <PolarAngleAxis dataKey="label" tick={{ fill: '#94a3b8', fontSize: 10.5 }} />
                  <PolarRadiusAxis angle={30} domain={[0, 100]} tick={false} axisLine={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0b101d',
                      borderColor: 'rgba(255,255,255,0.12)',
                      borderRadius: '0.75rem',
                      fontSize: '12px',
                      color: '#e2e8f0',
                    }}
                    formatter={(value: number, name: string) => [
                      name === 'avgScore' ? `${value} 分` : `${value}%`,
                      name === 'avgScore' ? '平均热度' : '相对密度',
                    ]}
                    labelFormatter={(_, payload) => {
                      const row = payload?.[0]?.payload as { domain: string; count: number } | undefined
                      return row ? `${row.domain} (${row.count} 条)` : ''
                    }}
                  />
                  <Radar
                    name="avgScore"
                    dataKey="avgScore"
                    stroke="#38BDF8"
                    fill="#38BDF8"
                    fillOpacity={0.22}
                    strokeWidth={2}
                  />
                  <Radar
                    name="density"
                    dataKey="density"
                    stroke="#A78BFA"
                    fill="#A78BFA"
                    fillOpacity={0.16}
                    strokeWidth={2}
                  />
                </RadarChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex h-full items-center justify-center text-xs text-slate-500">
                等待数据构建雷达图…
              </div>
            )}
          </div>
        )}
      </div>

      {/* Right: Cross-Platform Resonance + Topic Momentum Matrix */}
      <div className="panel-surface flex flex-col justify-between rounded-2xl p-5 lg:col-span-7">
        <div>
          <div className="mb-3 flex items-center justify-between gap-2">
            <div>
              <h2 className="font-display flex items-center gap-1.5 text-sm font-semibold text-white">
                <Flame className="h-4 w-4 text-amber-400" />
                话题动量与跨平台共振
              </h2>
              <p className="text-[11px] text-slate-400">
                同时出现在多个社区的标签代表高确定性技术趋势，点击即可筛选
              </p>
            </div>
            {activeTag && (
              <button
                type="button"
                onClick={() => onSelectTag('')}
                className="inline-flex cursor-pointer items-center gap-1 rounded-full border border-cyan-400/40 bg-cyan-400/15 px-2.5 py-1 text-[11px] font-medium text-cyan-200 transition hover:bg-cyan-400/25"
              >
                #{activeTag}
                <X className="h-3 w-3" />
              </button>
            )}
          </div>

          {/* Featured Resonance Strip */}
          {resonant.length > 0 && (
            <div className="mb-3.5 rounded-xl border border-violet-400/20 bg-gradient-to-r from-violet-500/[0.08] via-cyan-500/[0.06] to-transparent p-3">
              <div className="mb-2 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-violet-300">
                <Layers className="h-3 w-3" />
                Cross-Platform Resonance · 多平台共振热点
              </div>
              <div className="flex flex-wrap gap-1.5">
                {resonant.slice(0, 6).map((t) => {
                  const selected = activeTag.toLowerCase() === t.tag.toLowerCase()
                  return (
                    <button
                      key={t.tag}
                      type="button"
                      onClick={() => onSelectTag(selected ? '' : t.tag)}
                      className={`inline-flex cursor-pointer items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-medium transition ${
                        selected
                          ? 'border-cyan-300 bg-cyan-400/20 text-white'
                          : 'border-white/10 bg-[#0B101D]/80 text-slate-100 hover:border-cyan-400/40'
                      }`}
                    >
                      <span>#{t.tag}</span>
                      <span className="font-mono-num text-[10px] text-cyan-300">
                        {t.sources.length}源
                      </span>
                    </button>
                  )
                })}
              </div>
            </div>
          )}

          {/* Weighted Momentum Grid */}
          {topics.length > 0 ? (
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 md:grid-cols-4">
              {topics.slice(0, 16).map((topic) => {
                const selected = activeTag.toLowerCase() === topic.tag.toLowerCase()
                return (
                  <button
                    key={topic.tag}
                    type="button"
                    onClick={() => onSelectTag(selected ? '' : topic.tag)}
                    className={`group flex cursor-pointer flex-col justify-between gap-2 rounded-xl border p-2.5 text-left transition ${
                      selected
                        ? 'border-cyan-400 bg-cyan-400/15 shadow-[0_0_20px_-6px_rgba(56,189,248,0.5)]'
                        : 'border-white/[0.06] bg-white/[0.02] hover:border-white/15 hover:bg-white/[0.045]'
                    }`}
                  >
                    <div className="flex w-full items-center justify-between gap-1">
                      <span className="truncate text-xs font-semibold text-slate-100 group-hover:text-white">
                        #{topic.tag}
                      </span>
                      <span className="font-mono-num text-[11px] font-bold text-cyan-300">
                        {topic.momentum_score.toFixed(0)}
                      </span>
                    </div>

                    {/* Mini momentum progress bar */}
                    <div className="h-1 w-full overflow-hidden rounded-full bg-white/[0.06]">
                      <div
                        style={{ width: `${Math.min(100, topic.momentum_score)}%` }}
                        className={`h-full rounded-full ${
                          topic.cross_platform
                            ? 'bg-gradient-to-r from-cyan-400 to-violet-400'
                            : 'bg-slate-500/80'
                        }`}
                      />
                    </div>

                    <div className="flex w-full items-center justify-between gap-1">
                      <div className="flex items-center gap-1">
                        {topic.sources.map((src) => {
                          const m = SOURCE_META[src as SourceName]
                          return (
                            <span
                              key={src}
                              title={m?.label ?? src}
                              className={`h-1.5 w-1.5 rounded-full ${m?.dotClass ?? 'bg-slate-400'}`}
                            />
                          )
                        })}
                      </div>
                      <span className="font-mono-num text-[10px] text-slate-500">
                        ×{topic.count}
                      </span>
                    </div>
                  </button>
                )
              })}
            </div>
          ) : (
            <div className="flex h-[220px] items-center justify-center text-xs text-slate-500">
              等待多平台热点话题聚合…
            </div>
          )}
        </div>
      </div>
    </section>
  )
}
