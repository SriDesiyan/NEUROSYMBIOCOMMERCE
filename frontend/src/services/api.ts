import type {
  HealthInfo,
  LiveSession,
  OverviewMetrics,
  PolicyConfig,
  StoreProduct,
} from '../types/api'

const BASE = '/api'

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  })
  if (!res.ok) {
    const msg = await res.text()
    throw new Error(msg || `HTTP ${res.status}`)
  }
  return res.json() as Promise<T>
}

export const api = {
  health: () => req<HealthInfo>('/health'),
  overview: () => req<OverviewMetrics>('/overview'),
  store: () =>
    req<{
      policy: PolicyConfig
      policy_version: string
      mode: string
      read_only_official_data: boolean
      products: StoreProduct[]
    }>('/store'),
  updateSettings: (payload: Record<string, unknown>) =>
    req<{ updated: boolean; reason?: string; settings: HealthInfo['runtime_settings'] }>('/config/settings', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  startNegotiation: (payload: Record<string, unknown>) =>
    req<LiveSession>('/negotiations/start', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getNegotiation: (id: string) => req<LiveSession>(`/negotiations/${id}`),
  stepNegotiation: (id: string, manualTurn?: Record<string, unknown>) =>
    req<LiveSession>(`/negotiations/${id}/step`, {
      method: 'POST',
      body: manualTurn ? JSON.stringify(manualTurn) : undefined,
    }),
  autorunNegotiation: (id: string) =>
    req<LiveSession>(`/negotiations/${id}/autorun`, { method: 'POST' }),
  recommendBundles: (payload: { anchor_skus: string[]; buyer_budget?: number; max_bundle_items?: number }) =>
    req<{ bundles: any[] }>('/cartloom/recommend', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  runSecuritySuite: () => req<any>('/ruleseal/security-test', { method: 'POST' }),
  runBuyerForge: (payload: { suite: string; buyer_styles?: string[]; n: number; seed: number }) =>
    req<any>('/buyerforge/run', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  runBenchmarks: (payload: { n: number; seed: number; include_ablations: boolean }) =>
    req<any>('/benchmarks/run', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  listBenchmarks: () => req<{ runs: any[] }>('/benchmarks/runs'),
  listSessions: () => req<{ sessions: any[] }>('/dealtrace/sessions'),
  getSessionTraces: (id: string) => req<{ session: any; traces: any[] }>(`/dealtrace/sessions/${id}`),
  listSecurityEvents: () => req<{ events: any[] }>('/dealtrace/security-events'),
  verifyChain: () => req<any>('/dealtrace/verify-chain'),
}

export function subscribeEvents(onEvent: (ev: { event: string; data: any }) => void): () => void {
  const es = new EventSource(`${BASE}/events/stream`)
  const handler = (eventName: string) => (e: MessageEvent) => {
    try {
      onEvent({ event: eventName, data: JSON.parse(e.data) })
    } catch {
      // ignore ping / unparseable frames
    }
  }
  es.addEventListener('turn_trace', handler('turn_trace'))
  es.addEventListener('negotiation_start', handler('negotiation_start'))
  es.addEventListener('benchmark_complete', handler('benchmark_complete'))
  return () => es.close()
}
