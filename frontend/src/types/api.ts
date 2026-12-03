export interface StoreProduct {
  sku: string
  name: string
  category: string
  brand: string
  price: number
  cost: number
  stock: number
  floor_price: number
  min_margin_required: number
}

export interface PolicyConfig {
  currency: string
  max_rounds: number
  max_discount: number
  min_margin: Record<string, number>
  notes?: Record<string, string>
}

export interface SecurityEvent {
  category: string
  severity: 'low' | 'medium' | 'high' | 'critical'
  detail: string
  round: number
  blocked: boolean
  negotiation_id?: string
  timestamp?: string
  offer_id?: string
}

export interface BuyerBelief {
  behaviour_estimates: Record<string, number>
  wtp_interval: { low: number; mode: number; high: number }
  confidence: number
  concession_velocity: number
  concession_acceleration: number
  estimated_deadline: number
  stubborn_prob: number
  infeasible_prob: number
  evidence: string[]
}

export interface CandidateAction {
  action_id: string
  strategy: string
  label: string
  items: Array<{ sku: string; qty: number; unit_price: number }>
  total_price: number
  total_list_price: number
  total_cost?: number
  profit?: number
  margin_pct?: number
  discount_pct: number
  value_if_accepted?: number
  prior_prob: number
  accept_prob: number
  expected_profit?: number
  expected_value?: number
  deadlock_risk: number
  uncertainty: number
  utility_score: number
  visit_count: number
  policy_valid: boolean
  pruned_reason?: string | null
  explanation: string
}

export interface TwinNodeData {
  id: string
  kind: 'observed' | 'current_state' | 'selected_candidate' | 'simulated_candidate' | 'predicted_outcome' | 'pruned_invalid'
  label: string
  round: number
  total_price?: number
  visit_count?: number
  accept_prob?: number
  deadlock_prob?: number
  expected_value?: number
  expected_profit?: number
  profit?: number
  margin_pct?: number
  uncertainty?: number
  utility_score?: number
  selected: boolean
  policy_valid: boolean
  pruned_reason?: string | null
  explanation?: string
}

export interface TwinEdgeData {
  id: string
  source: string
  target: string
  kind: 'observed' | 'selected' | 'simulated' | 'pruned'
  label?: string
}

export interface TwinSnapshot {
  negotiation_id: string
  round: number
  disclaimer: string
  simulations_run: number
  decision_latency_ms: number
  selected_action_id: string
  selected_strategy: string
  nodes: TwinNodeData[]
  edges: TwinEdgeData[]
  tradeoff_curve: Array<{
    action_id: string
    label: string
    total_price: number
    profit: number
    accept_prob: number
    expected_profit: number
    utility_score: number
    selected: boolean
  }>
}

export interface ProofCertificate {
  offer_id: string
  policy_version: string
  action_type: string
  validation: Record<string, boolean>
  decision: 'approved' | 'rejected'
  violations: Array<{ kind: string; detail: string }>
  certificate_hash: string
}

export interface TurnDiagnostics {
  negotiation_id: string
  round: number
  parsed_type: string
  sanitized_text: string
  security_events: SecurityEvent[]
  belief: BuyerBelief | null
  candidates: CandidateAction[]
  twin_snapshot: TwinSnapshot | null
  selected_action: CandidateAction | null
  certificate: ProofCertificate | null
  latency_ms: number
}

export interface LiveSession {
  negotiation_id: string
  buyer_mode: string
  status: string
  ended_reason: string | null
  round: number
  max_rounds: number
  items: Array<{
    sku: string
    qty: number
    name: string
    category: string
    brand: string
    list_price: number
    cost: number
    floor_price: number
    stock: number
  }>
  total_list_price: number
  total_cost: number
  total_floor: number
  deal: Array<{ sku: string; qty: number; unit_price: number }> | null
  final_price: number
  realized_profit: number
  margin_kept: number
  policy_violations: number
  truth_violations: number
  security_events: SecurityEvent[]
  transcript: Array<{
    from: 'buyer' | 'seller'
    round: number
    type: string
    items?: Array<{ sku: string; qty: number; unit_price?: number }>
    text?: string
    violations?: Array<{ kind: string; detail: string }>
  }>
  latest_diagnostics: TurnDiagnostics | null
  belief_trajectory: Array<BuyerBelief & { round: number }>
  avg_latency_ms: number
}

export interface HealthInfo {
  status: string
  project: string
  team: string
  policy_version: string
  ortools_available: boolean
  store_sku_count: number
  in_stock_count: number
  runtime_settings: {
    mode: string
    mcts_simulations: number
    decision_budget_ms: number
    risk_aversion: number
    deadlock_penalty: number
    seed: number
    llm_enabled: boolean
    llm_provider: string
    llm_model: string
  }
}

export interface OverviewMetrics {
  total_sessions: number
  completed_negotiations: number
  successful_deals: number
  deal_completion_rate: number
  total_realized_profit: number
  average_margin_kept: number
  policy_violations: number
  truth_violations: number
  average_rounds: number
  average_latency_ms: number
  security_events: number
  recent_sessions: any[]
  benchmark_runs: any[]
  hash_chain: { valid: boolean; entries: number; head_hash?: string; note?: string }
  health: HealthInfo
}
