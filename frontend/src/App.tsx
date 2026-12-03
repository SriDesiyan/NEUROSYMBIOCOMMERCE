import React, { useCallback, useEffect, useState } from 'react'
import { CommandLayout, type PageId } from './layouts/CommandLayout'
import { api, subscribeEvents } from './services/api'
import type { HealthInfo, LiveSession, OverviewMetrics, PolicyConfig, StoreProduct } from './types/api'
import { OverviewPage } from './pages/OverviewPage'
import { LiveStudioPage } from './pages/LiveStudioPage'
import { DealMirrorPage } from './pages/DealMirrorPage'
import { MotiveMapPage } from './pages/MotiveMapPage'
import { MarginCartPage } from './pages/MarginCartPage'
import { RuleSealPage } from './pages/RuleSealPage'
import { BuyerForgePage } from './pages/BuyerForgePage'
import { BenchmarksPage } from './pages/BenchmarksPage'
import { DealTracePage } from './pages/DealTracePage'
import { StoreConfigPage } from './pages/StoreConfigPage'

export function App() {
  const [page, setPage] = useState<PageId>('overview')
  const [darkMode, setDarkMode] = useState<boolean>(true)
  const [sseConnected, setSseConnected] = useState<boolean>(false)
  const [overview, setOverview] = useState<OverviewMetrics | null>(null)
  const [health, setHealth] = useState<HealthInfo | null>(null)
  const [products, setProducts] = useState<StoreProduct[]>([])
  const [policy, setPolicy] = useState<PolicyConfig | null>(null)
  const [liveSession, setLiveSession] = useState<LiveSession | null>(null)
  const [loadingOverview, setLoadingOverview] = useState<boolean>(true)
  const [runningQuick, setRunningQuick] = useState<boolean>(false)

  useEffect(() => {
    document.documentElement.classList.toggle('dark', darkMode)
  }, [darkMode])

  const loadAll = useCallback(async () => {
    try {
      const [ov, st] = await Promise.all([api.overview(), api.store()])
      setOverview(ov)
      setHealth(ov.health)
      setProducts(st.products)
      setPolicy(st.policy)
    } catch {
      // backend might be booting
    } finally {
      setLoadingOverview(false)
    }
  }, [])

  useEffect(() => {
    loadAll()
    const unsub = subscribeEvents(() => {
      setSseConnected(true)
      api.overview().then((ov) => {
        setOverview(ov)
        setHealth(ov.health)
      }).catch(() => {})
    })
    setSseConnected(true)
    return () => unsub()
  }, [loadAll])

  const handleRunQuickArena = async () => {
    setRunningQuick(true)
    try {
      await api.runBuyerForge({ suite: 'official', n: 15, seed: 42 })
      await loadAll()
    } finally {
      setRunningQuick(false)
    }
  }

  return (
    <CommandLayout
      activePage={page}
      onSelectPage={setPage}
      darkMode={darkMode}
      onToggleTheme={() => setDarkMode((d) => !d)}
      sseConnected={sseConnected}
      health={health}
    >
      {page === 'overview' && (
        <OverviewPage
          overview={overview}
          loading={loadingOverview}
          onNavigate={setPage}
          onRunQuickArena={handleRunQuickArena}
          runningQuick={runningQuick}
        />
      )}
      {page === 'studio' && (
        <LiveStudioPage
          products={products}
          session={liveSession}
          onSessionUpdate={(s) => {
            setLiveSession(s)
            loadAll()
          }}
        />
      )}
      {page === 'dealmirror' && <DealMirrorPage session={liveSession} />}
      {page === 'motivemap' && <MotiveMapPage session={liveSession} />}
      {page === 'margincart' && <MarginCartPage products={products} session={liveSession} />}
      {page === 'ruleseal' && <RuleSealPage session={liveSession} />}
      {page === 'buyerforge' && <BuyerForgePage />}
      {page === 'benchmarks' && <BenchmarksPage />}
      {page === 'dealtrace' && <DealTracePage />}
      {page === 'store' && (
        <StoreConfigPage products={products} policy={policy} health={health} onRefresh={loadAll} />
      )}
    </CommandLayout>
  )
}

export default App
