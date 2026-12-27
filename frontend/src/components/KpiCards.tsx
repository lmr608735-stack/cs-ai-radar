import { Activity, Flame, Layers, Rocket } from 'lucide-react'
import type { HotspotsResponse } from '../types'

interface KpiCardsProps {
  totalItems: number
  hotspots: HotspotsResponse | null
}

export function KpiCards({ totalItems, hotspots }: KpiCardsProps) {
  const activeTopics = hotspots?.topics.length ?? 0
  const resonantCount = hotspots?.resonant_topics.length ?? 0
  const fastest = hotspots?.fastest_rising?.[0]

  const cards = [
    {
      label: '追踪信号总数',
      value: String(totalItems),
      hint: '跨 4 大平台实时去重入库',
      icon: Activity,
      accent: 'text-cyan-300 bg-cyan-500/10 border-cyan-500/25',
    },
    {
      label: '活跃热点话题',
      value: String(activeTopics),
      hint: hotspots?.domains?.[0]?.count
        ? `核心赛道: ${hotspots.domains[0].domain}`
        : '等待热点聚类',
      icon: Flame,
      accent: 'text-amber-300 bg-amber-500/10 border-amber-500/25',
    },
    {
      label: '跨平台共振话题',
      value: String(resonantCount),
      hint: resonantCount
        ? `Top: #${hotspots!.resonant_topics[0].tag}`
        : '同时出现在 ≥2 平台',
      icon: Layers,
      accent: 'text-indigo-300 bg-indigo-500/10 border-indigo-500/25',
    },
    {
      label: '飙升榜首项目',
      value: fastest ? fastest.velocity_score.toFixed(1) : '--',
      hint: fastest ? fastest.title : '按实时动量速度评估',
      icon: Rocket,
      accent: 'text-emerald-300 bg-emerald-500/10 border-emerald-500/25',
    },
  ]

  return (
    <section className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
      {cards.map((card) => {
        const Icon = card.icon
        return (
          <div
            key={card.label}
            className="group rounded-2xl border border-slate-800/90 bg-[#111827]/85 p-4 transition hover:border-slate-700 hover:bg-[#161F33]/90"
          >
            <div className="flex items-start justify-between gap-2">
              <span className="text-xs font-medium text-slate-400">{card.label}</span>
              <span className={`inline-flex h-8 w-8 items-center justify-center rounded-lg border ${card.accent}`}>
                <Icon className="h-4 w-4" />
              </span>
            </div>
            <div className="mt-2 font-mono text-2xl font-bold tracking-tight text-slate-100">
              {card.value}
            </div>
            <p className="mt-1 truncate text-xs text-slate-400" title={card.hint}>
              {card.hint}
            </p>
          </div>
        )
      })}
    </section>
  )
}
