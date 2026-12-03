import React from 'react'
import {
  Activity,
  BarChart3,
  Brain,
  Database,
  FileSearch,
  GitBranch,
  MessageSquare,
  Moon,
  Scale,
  Settings,
  ShieldCheck,
  Sun,
  Swords,
} from 'lucide-react'
import { BrandMark } from '../components/BrandMark'
import type { HealthInfo } from '../types/api'

export type PageId =
  | 'overview'
  | 'studio'
  | 'dealmirror'
  | 'motivemap'
  | 'margincart'
  | 'ruleseal'
  | 'buyerforge'
  | 'benchmarks'
  | 'dealtrace'
  | 'store'

interface NavItem {
  id: PageId
  label: string
  sub: string
  icon: React.FC<{ className?: string }>
}

export const NAV_ITEMS: NavItem[] = [
  { id: 'overview', label: 'Overview', sub: 'Realized telemetry', icon: Activity },
  { id: 'studio', label: 'Live Studio', sub: 'Interactive bargaining', icon: MessageSquare },
  { id: 'dealmirror', label: 'DealMirror Twin', sub: 'Counterfactual MCTS tree', icon: GitBranch },
  { id: 'motivemap', label: 'MotiveMap', sub: 'Bayesian buyer model', icon: Brain },
  { id: 'margincart', label: 'MarginPilot & CartLoom', sub: 'Profit & OR-Tools bundles', icon: Scale },
  { id: 'ruleseal', label: 'RuleSeal Security', sub: 'Deterministic gatekeeper', icon: ShieldCheck },
  { id: 'buyerforge', label: 'BuyerForge Arena', sub: 'Batch & adversarial sim', icon: Swords },
  { id: 'benchmarks', label: 'Benchmarks', sub: 'Baselines & ablations', icon: BarChart3 },
  { id: 'dealtrace', label: 'DealTrace Audit', sub: 'Hash-chained logs', icon: FileSearch },
  { id: 'store', label: 'Store & Config', sub: 'Catalog & budgets', icon: Settings },
]

interface Props {
  activePage: PageId
  onSelectPage: (p: PageId) => void
  darkMode: boolean
  onToggleTheme: () => void
  sseConnected: boolean
  health: HealthInfo | null
  children: React.ReactNode
}

export const CommandLayout: React.FC<Props> = ({
  activePage,
  onSelectPage,
  darkMode,
  onToggleTheme,
  sseConnected,
  health,
  children,
}) => {
  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-navy-950 text-slate-900 dark:text-slate-100">
      {/* Sidebar Rail */}
      <aside className="w-72 shrink-0 border-r border-slate-200 dark:border-navy-800 bg-white dark:bg-navy-900 flex flex-col">
        <div className="px-5 py-5 border-b border-slate-200 dark:border-navy-800 flex items-center gap-3">
          <BrandMark className="w-10 h-10 shrink-0" />
          <div className="min-w-0">
            <div className="font-bold text-sm tracking-tight text-navy-900 dark:text-white truncate">
              NeuroSymbioCommerce
            </div>
            <div className="text-[11px] font-medium text-tealx-600 dark:text-tealx-400 tracking-wide uppercase">
              Team TECH AVERIX · PS2
            </div>
          </div>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon
            const active = activePage === item.id
            return (
              <button
                key={item.id}
                onClick={() => onSelectPage(item.id)}
                className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-left transition-colors ${
                  active
                    ? 'bg-navy-900 text-white dark:bg-tealx-500/15 dark:text-tealx-300 border border-navy-800 dark:border-tealx-500/30'
                    : 'text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-navy-800/70'
                }`}
              >
                <Icon className={`w-4 h-4 shrink-0 ${active ? 'text-tealx-400' : 'text-slate-400'}`} />
                <div className="min-w-0">
                  <div className="text-xs font-semibold truncate">{item.label}</div>
                  <div className={`text-[10px] truncate ${active ? 'text-slate-300 dark:text-tealx-400/80' : 'text-slate-400'}`}>
                    {item.sub}
                  </div>
                </div>
              </button>
            )
          })}
        </nav>

        {/* System Status Footer */}
        <div className="p-4 border-t border-slate-200 dark:border-navy-800 space-y-2 text-[11px]">
          <div className="flex items-center justify-between">
            <span className="text-slate-500 dark:text-slate-400 flex items-center gap-1.5">
              <span className={`w-2 h-2 rounded-full ${sseConnected ? 'bg-emerald-500' : 'bg-amber-500'}`} />
              Live Telemetry
            </span>
            <span className="font-mono font-medium">{sseConnected ? 'SSE Active' : 'Polling'}</span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-slate-500 dark:text-slate-400 flex items-center gap-1.5">
              <Database className="w-3 h-3" /> Solver
            </span>
            <span className="font-mono text-tealx-600 dark:text-tealx-400">
              {health?.ortools_available ? 'OR-Tools CP-SAT' : 'Deterministic'}
            </span>
          </div>
          {health && (
            <div className="flex items-center justify-between">
              <span className="text-slate-500 dark:text-slate-400">Policy Hash</span>
              <span className="font-mono text-[10px] bg-slate-100 dark:bg-navy-800 px-1.5 py-0.5 rounded">
                {health.policy_version}
              </span>
            </div>
          )}
        </div>
      </aside>

      {/* Main Workspace */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-14 border-b border-slate-200 dark:border-navy-800 bg-white/90 dark:bg-navy-900/90 backdrop-blur px-6 flex items-center justify-between shrink-0">
          <div className="flex items-center gap-3">
            <span className="text-xs font-semibold uppercase tracking-wider text-tealx-600 dark:text-tealx-400">
              Autonomous Commerce Command Center
            </span>
            <span className="hidden md:inline-block text-xs text-slate-400">|</span>
            <span className="hidden md:inline-block text-xs text-slate-500 dark:text-slate-400">
              Think · Simulate · Optimize · Verify · Negotiate
            </span>
          </div>
          <div className="flex items-center gap-3">
            <span
              className={`text-[11px] font-medium px-2.5 py-1 rounded-full border ${
                health?.runtime_settings.mode === 'official_readonly'
                  ? 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-800'
                  : 'bg-tealx-500/10 text-tealx-700 border-tealx-500/30 dark:text-tealx-300'
              }`}
            >
              {health?.runtime_settings.mode === 'official_readonly' ? 'Official Read-Only' : 'Simulation Mode'}
            </span>
            <button
              onClick={onToggleTheme}
              aria-label="Toggle theme"
              className="p-2 rounded-lg border border-slate-200 dark:border-navy-700 hover:bg-slate-100 dark:hover:bg-navy-800 transition-colors"
            >
              {darkMode ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-navy-800" />}
            </button>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-6">{children}</main>
      </div>
    </div>
  )
}
