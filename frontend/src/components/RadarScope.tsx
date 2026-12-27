import { useMemo, useState } from 'react'
import { ArrowUpRight, Flame, Radio } from 'lucide-react'
import { SOURCE_META, type RadarItem, type SourceName } from '../types'

interface RadarScopeProps {
  items: RadarItem[]
  isRefreshing: boolean
  fastestItem?: RadarItem
}

const DOMAIN_ANGLE: Record<string, number> = {
  'LLM & Agents': 0,
  'Multimodal & Vision': 45,
  'ML Systems & Infra': 90,
  'Systems & Distributed': 135,
  'Security & Crypto': 180,
  'DevTools & Languages': 225,
  'Robotics & Embodied AI': 270,
  'Theory & Algorithms': 315,
}

const DOMAIN_AXIS_LABEL: Array<{ label: string; angle: number }> = [
  { label: 'LLM', angle: 0 },
  { label: 'VLM', angle: 45 },
  { label: 'INFRA', angle: 90 },
  { label: 'SYS', angle: 135 },
  { label: 'SEC', angle: 180 },
  { label: 'DEV', angle: 225 },
  { label: 'ROBO', angle: 270 },
  { label: 'THEORY', angle: 315 },
]

const SOURCE_COLOR: Record<SourceName, string> = {
  github: '#38BDF8',
  labs: '#FB7185',
  hackernews: '#F59E0B',
  arxiv: '#A78BFA',
  huggingface: '#34D399',
}

function hashOffset(str: string): number {
  let h = 0
  for (let i = 0; i < str.length; i += 1) {
    h = (h * 31 + str.charCodeAt(i)) % 360
  }
  return ((h % 34) - 17)
}

export function RadarScope({ items, isRefreshing, fastestItem }: RadarScopeProps) {
  const [hovered, setHovered] = useState<RadarItem | null>(null)

  const blips = useMemo(() => {
    const top = [...items]
      .sort((a, b) => b.radar_score - a.radar_score)
      .slice(0, 26)

    return top.map((item, idx) => {
      const baseAngle = DOMAIN_ANGLE[item.domain] ?? (idx * 37) % 360
      const angleDeg = baseAngle + hashOffset(item.id) - 90
      const rad = (angleDeg * Math.PI) / 180
      // Higher score -> closer to the glowing center bullseye (r between 24 and 112)
      const normalized = Math.max(0, Math.min(100, item.radar_score))
      const radius = 114 - (normalized / 100) * 86
      const cx = 150 + Math.cos(rad) * radius
      const cy = 150 + Math.sin(rad) * radius
      return {
        item,
        cx,
        cy,
        color: SOURCE_COLOR[item.source as SourceName] ?? '#38BDF8',
        isHot: idx < 4,
      }
    })
  }, [items])

  const active = hovered ?? fastestItem ?? blips[0]?.item ?? null

  return (
    <div className="panel-surface relative flex h-full flex-col justify-between overflow-hidden rounded-2xl p-5">
      {/* Subtle top header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Radio className="h-4 w-4 text-cyan-400" />
          <span className="font-display text-xs font-semibold uppercase tracking-[0.14em] text-slate-300">
            Live Radar Scope
          </span>
        </div>
        <span className="font-mono-num text-[11px] text-slate-400">
          TOP {blips.length} SIGNALS
        </span>
      </div>

      {/* Concentric SVG Radar */}
      <div className="relative mx-auto my-2 flex w-full max-w-[268px] items-center justify-center">
        <svg viewBox="0 0 300 300" className="h-auto w-full overflow-visible">
          <defs>
            <radialGradient id="radarBg" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stopColor="rgba(56, 189, 248, 0.14)" />
              <stop offset="60%" stopColor="rgba(15, 23, 42, 0.25)" />
              <stop offset="100%" stopColor="rgba(5, 7, 11, 0)" />
            </radialGradient>
            <linearGradient id="sweepGrad" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="rgba(56, 189, 248, 0)" />
              <stop offset="100%" stopColor="rgba(56, 189, 248, 0.34)" />
            </linearGradient>
          </defs>

          {/* Radar disc */}
          <circle cx="150" cy="150" r="120" fill="url(#radarBg)" />

          {/* Concentric rings */}
          {[32, 62, 92, 120].map((r) => (
            <circle
              key={r}
              cx="150"
              cy="150"
              r={r}
              fill="none"
              stroke="rgba(148, 163, 184, 0.14)"
              strokeDasharray={r === 62 ? '3 3' : undefined}
              strokeWidth="1"
            />
          ))}

          {/* Crosshair axes */}
          {[0, 45, 90, 135].map((deg) => {
            const rad = (deg * Math.PI) / 180
            const x1 = 150 + Math.cos(rad) * 120
            const y1 = 150 + Math.sin(rad) * 120
            const x2 = 150 - Math.cos(rad) * 120
            const y2 = 150 - Math.sin(rad) * 120
            return (
              <line
                key={deg}
                x1={x1}
                y1={y1}
                x2={x2}
                y2={y2}
                stroke="rgba(148, 163, 184, 0.1)"
                strokeWidth="1"
              />
            )
          })}

          {/* Axis domain labels */}
          {DOMAIN_AXIS_LABEL.map(({ label, angle }) => {
            const rad = ((angle - 90) * Math.PI) / 180
            const x = 150 + Math.cos(rad) * 136
            const y = 150 + Math.sin(rad) * 136
            return (
              <text
                key={label}
                x={x}
                y={y}
                textAnchor="middle"
                dominantBaseline="central"
                fill="rgba(148, 163, 184, 0.65)"
                fontSize="8.5"
                fontFamily="JetBrains Mono, monospace"
                letterSpacing="0.06em"
              >
                {label}
              </text>
            )
          })}

          {/* Rotating sweep wedge */}
          <g className={isRefreshing ? 'animate-radar-sweep-fast' : 'animate-radar-sweep'}>
            <path
              d="M 150 150 L 150 30 A 120 120 0 0 1 226 58 Z"
              fill="url(#sweepGrad)"
              opacity="0.7"
            />
            <line
              x1="150"
              y1="150"
              x2="150"
              y2="30"
              stroke="rgba(56, 189, 248, 0.85)"
              strokeWidth="1.4"
            />
          </g>

          {/* Center core */}
          <circle cx="150" cy="150" r="3.5" fill="#38BDF8" />

          {/* Signal blips */}
          {blips.map(({ item, cx, cy, color, isHot }) => {
            const isSelected = active?.id === item.id
            return (
              <g
                key={item.id}
                className="cursor-pointer"
                onMouseEnter={() => setHovered(item)}
                onFocus={() => setHovered(item)}
                onClick={() => window.open(item.url, '_blank', 'noopener,noreferrer')}
              >
                {(isHot || isSelected) && (
                  <circle
                    cx={cx}
                    cy={cy}
                    r={isSelected ? 7 : 5}
                    fill={color}
                    opacity="0.35"
                    className="animate-blip-ping"
                  />
                )}
                <circle
                  cx={cx}
                  cy={cy}
                  r={isSelected ? 5 : isHot ? 4 : 3}
                  fill={color}
                  stroke={isSelected ? '#FFFFFF' : '#05070B'}
                  strokeWidth={isSelected ? 1.5 : 1}
                />
              </g>
            )
          })}
        </svg>
      </div>

      {/* Focused blip / fastest rising spotlight */}
      {active ? (
        <a
          href={active.url}
          target="_blank"
          rel="noreferrer"
          className="group mt-1 flex items-start justify-between gap-3 rounded-xl border border-white/8 bg-white/[0.03] px-3.5 py-2.5 transition hover:border-cyan-400/35 hover:bg-white/[0.06]"
        >
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-1.5 text-[10px]">
              <span className="inline-flex items-center gap-1 font-medium text-amber-300">
                <Flame className="h-3 w-3" />
                {hovered ? '当前锁定信号' : '飙升榜首'}
              </span>
              <span className="text-slate-600">·</span>
              <span className="text-slate-400">
                {SOURCE_META[active.source as SourceName]?.label ?? active.source}
              </span>
              <span className="text-slate-600">·</span>
              <span className="font-mono-num text-cyan-300">
                热度 {active.radar_score.toFixed(0)}
              </span>
            </div>
            <p className="mt-1 truncate text-xs font-medium text-slate-100 group-hover:text-cyan-200">
              {active.title}
            </p>
          </div>
          <ArrowUpRight className="mt-1 h-4 w-4 shrink-0 text-slate-500 transition group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-cyan-300" />
        </a>
      ) : (
        <div className="rounded-xl border border-white/5 bg-white/[0.02] px-3 py-2 text-center text-xs text-slate-500">
          等待雷达锁定实时信号…
        </div>
      )}
    </div>
  )
}
