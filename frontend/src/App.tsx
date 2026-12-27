import { useCallback, useEffect, useState } from 'react'
import {
  fetchAnomalies,
  fetchBrief,
  fetchHealth,
  fetchHotspots,
  fetchItems,
  fetchPredictions,
  triggerRefresh,
  type SortKey,
} from './api'
import { AnalyticsSection } from './components/AnalyticsSection'
import { BriefPanel } from './components/BriefPanel'
import { Header } from './components/Header'
import { PredictionPanel } from './components/PredictionPanel'
import { RadarScope } from './components/RadarScope'
import { SignalFeed } from './components/SignalFeed'
import type {
  HealthResponse,
  HotspotsResponse,
  Prediction,
  PredictionStats,
  RadarBrief,
  RadarItem,
} from './types'

export default function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [hotspots, setHotspots] = useState<HotspotsResponse | null>(null)
  const [brief, setBrief] = useState<RadarBrief | null>(null)
  const [anomalies, setAnomalies] = useState<RadarItem[]>([])
  const [predictions, setPredictions] = useState<Prediction[]>([])
  const [predStats, setPredStats] = useState<PredictionStats | null>(null)
  const [draftPredictItem, setDraftPredictItem] = useState<RadarItem | null>(null)

  const [items, setItems] = useState<RadarItem[]>([])
  const [radarItems, setRadarItems] = useState<RadarItem[]>([])
  const [total, setTotal] = useState(0)
  const [loadingItems, setLoadingItems] = useState(true)
  const [sseConnected, setSseConnected] = useState(false)
  const [isRefreshing, setIsRefreshing] = useState(false)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  const [source, setSource] = useState('all')
  const [stage, setStage] = useState('all')
  const [domain, setDomain] = useState('all')
  const [tag, setTag] = useState('')
  const [q, setQ] = useState('')
  const [sort, setSort] = useState<SortKey>('radar_score')

  const loadPredictions = useCallback(async () => {
    try {
      const res = await fetchPredictions()
      setPredictions(res.items)
      setPredStats(res.stats)
    } catch {
      // ignore transient error
    }
  }, [])

  const loadDashboard = useCallback(async () => {
    try {
      const [h, hs, br, anom, topPool] = await Promise.all([
        fetchHealth(),
        fetchHotspots(),
        fetchBrief(),
        fetchAnomalies(4),
        fetchItems({
          source: 'all',
          stage: 'all',
          domain: 'all',
          tag: '',
          q: '',
          sort: 'radar_score',
          limit: 30,
        }),
      ])
      setHealth(h)
      setIsRefreshing(h.is_refreshing)
      setHotspots(hs)
      setBrief(br)
      setAnomalies(anom.items)
      setRadarItems(topPool.items)
      setErrorMsg(null)
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : '无法连接到雷达后端服务')
    }
  }, [])

  const loadItems = useCallback(async () => {
    setLoadingItems(true)
    try {
      const res = await fetchItems({ source, stage, domain, tag, q, sort, limit: 60 })
      setItems(res.items)
      setTotal(res.total)
      setErrorMsg(null)
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : '加载信号列表失败')
    } finally {
      setLoadingItems(false)
    }
  }, [source, stage, domain, tag, q, sort])

  useEffect(() => {
    void loadDashboard()
    void loadPredictions()
  }, [loadDashboard, loadPredictions])

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadItems()
    }, q ? 200 : 0)
    return () => window.clearTimeout(timer)
  }, [loadItems, q])

  useEffect(() => {
    const es = new EventSource('/api/stream')

    es.onopen = () => setSseConnected(true)
    es.onerror = () => setSseConnected(false)

    es.addEventListener('connected', (event) => {
      setSseConnected(true)
      try {
        const data = JSON.parse((event as MessageEvent).data) as { is_refreshing?: boolean }
        if (typeof data.is_refreshing === 'boolean') setIsRefreshing(data.is_refreshing)
      } catch {
        // ignore parse errors
      }
    })

    es.addEventListener('sync_started', () => {
      setIsRefreshing(true)
    })

    es.addEventListener('source_done', () => {
      void fetchHealth().then(setHealth).catch(() => undefined)
    })

    es.addEventListener('sync_completed', () => {
      setIsRefreshing(false)
      void loadDashboard()
      void loadItems()
    })

    return () => {
      es.close()
      setSseConnected(false)
    }
  }, [loadDashboard, loadItems])

  const handleRefresh = async () => {
    setIsRefreshing(true)
    try {
      await triggerRefresh(false)
    } catch {
      setIsRefreshing(false)
    }
  }

  const handlePredictItem = (item: RadarItem) => {
    setDraftPredictItem(item)
    document.getElementById('prediction-journal')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  const domainOptions = (hotspots?.domains ?? []).map((d) => d.domain)

  return (
    <div className="min-h-screen text-slate-100">
      <Header
        health={health}
        sseConnected={sseConnected}
        isRefreshing={isRefreshing}
        activeSource={source}
        onSelectSource={setSource}
        onRefresh={handleRefresh}
      />

      <main className="mx-auto max-w-7xl space-y-5 px-4 py-6 sm:px-6">
        {errorMsg && (
          <div className="rounded-xl border border-rose-500/35 bg-rose-950/40 px-4 py-2.5 text-xs text-rose-200">
            连接异常：{errorMsg}
          </div>
        )}

        {/* Hero Asymmetric Bento: Editorial Intelligence Brief (7) + Interactive Live Radar Scope (5) */}
        <section className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="lg:col-span-7">
            <BriefPanel brief={brief} health={health} hotspots={hotspots} />
          </div>
          <div className="lg:col-span-5">
            <RadarScope
              items={radarItems}
              isRefreshing={isRefreshing}
              fastestItem={hotspots?.fastest_rising?.[0]}
            />
          </div>
        </section>

        {/* Weekly Anomalies + Prediction & Review Journal */}
        <PredictionPanel
          anomalies={anomalies}
          predictions={predictions}
          stats={predStats}
          draftItem={draftPredictItem}
          onClearDraft={() => setDraftPredictItem(null)}
          onChanged={() => void loadPredictions()}
        />

        {/* Analytics Bento: Domain Heat Rank/Radar (5) + Resonance & Momentum Matrix (7) */}
        <AnalyticsSection
          hotspots={hotspots}
          activeTag={tag}
          activeDomain={domain}
          onSelectTag={(next) => setTag(next)}
          onSelectDomain={(next) => setDomain(domain === next ? 'all' : next)}
        />

        {/* Signal Feed: Multi-Layer Filter + Editorial Cards & Terminal Table */}
        <SignalFeed
          items={items}
          total={total}
          loading={loadingItems}
          source={source}
          stage={stage}
          domain={domain}
          tag={tag}
          q={q}
          sort={sort}
          domains={domainOptions}
          onSourceChange={setSource}
          onStageChange={setStage}
          onDomainChange={setDomain}
          onTagChange={setTag}
          onSearchChange={setQ}
          onSortChange={setSort}
          onPredictItem={handlePredictItem}
        />

        <footer className="border-t border-white/[0.06] pb-8 pt-5 text-center font-mono-num text-[11px] text-slate-500">
          CS·AI RADAR · OPEN-SOURCE &amp; LAB INTELLIGENCE · GITHUB / LABS / HN / ARXIV / HUGGING FACE
        </footer>
      </main>
    </div>
  )
}
