import React from 'react'
import { ArrowRight, CheckCircle2, Clock, Lock, Play, ShieldAlert, TrendingUp } from 'lucide-react'
import type { OverviewMetrics } from '../types/api'
import { TwinEmptyIllustration } from '../components/BrandMark'
import type { PageId } from '../layouts/CommandLayout'

interface Props {
  overview: OverviewMetrics | null
  loading: boolean
  onNavigate: (p: PageId) => void
  onRunQuickArena: () => void
  runningQuick: boolean
}

export const OverviewPage: React.FC<Props> = ({
  overview,
  loading,
  onNavigate,
  onRunQuickArena,
  runningQuick,
}) => {
  if (loading && !overview) {
    return <div className="p-8 text-sm text-slate-500">Loading real-time backend telemetry...</div>
  }

  const completed = overview?.completed_negotiations ?? 0
  const hasData = (overview?.total_sessions ?? 0) > 0 || (overview?.benchmark_runs?.length ?? 0) > 0

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">System Overview</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Realized economic telemetry, deterministic policy verification, and negotiation activity recorded by DealTrace.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={() => onNavigate('studio')}
            className="px-4 py-2 rounded-lg bg-navy-900 dark:bg-tealx-600 text-white text-xs font-semibold hover:opacity-95 flex items-center gap-2"
          >
            <Play className="w-3.5 h-3.5" /> Open Live Studio
          </button>
          <button
            onClick={onRunQuickArena}
            disabled={runningQuick}
            className="px-4 py-2 rounded-lg border border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-900 text-xs font-semibold hover:bg-slate-50 dark:hover:bg-navy-800 disabled:opacity-50"
          >
            {runningQuick ? 'Running 15-Case Arena...' : 'Run Quick 15-Case Arena'}
          </button>
        </div>
      </div>

      {/* KPI Grid — 100% Backend Grounded */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
        <KpiCard
          label="Completed Negotiations"
          value={String(completed)}
          sub={`${overview?.total_sessions ?? 0} total logged`}
          icon={TrendingUp}
        />
        <KpiCard
          label="Successful Deals"
          value={String(overview?.successful_deals ?? 0)}
          sub={`${((overview?.deal_completion_rate ?? 0) * 100).toFixed(1)}% completion rate`}
          icon={CheckCircle2}
          accent="teal"
        />
        <KpiCard
          label="Total Realized Profit"
          value={`₹${(overview?.total_realized_profit ?? 0).toLocaleString()}`}
          sub={`Avg margin kept: ${((overview?.average_margin_kept ?? 0) * 100).toFixed(1)}%`}
          icon={TrendingUp}
          accent="cyan"
        />
        <KpiCard
          label="Policy / Truth Violations"
          value={`${overview?.policy_violations ?? 0} / ${overview?.truth_violations ?? 0}`}
          sub={`${overview?.security_events ?? 0} adversarial triggers blocked`}
          icon={ShieldAlert}
          accent={(overview?.policy_violations ?? 0) === 0 ? 'emerald' : 'rose'}
        />
        <KpiCard
          label="Decision Latency"
          value={`${(overview?.average_latency_ms ?? 0).toFixed(1)} ms`}
          sub={`Avg ${(overview?.average_rounds ?? 0).toFixed(1)} rounds/session`}
          icon={Clock}
        />
      </div>

      {/* Hash Chain Verification Banner */}
      <div className="rounded-xl border border-slate-200 dark:border-navy-800 bg-white dark:bg-navy-900 p-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="p-2 rounded-lg bg-tealx-500/10 text-tealx-600 dark:text-tealx-400">
            <Lock className="w-4 h-4" />
          </div>
          <div>
            <div className="text-xs font-semibold">DealTrace Tamper-Evident Audit Ledger</div>
            <div className="text-xs text-slate-500 dark:text-slate-400">
              SHA-256 hash chain across {overview?.hash_chain.entries ?? 0} trace entries:{' '}
              <span className={overview?.hash_chain.valid ? 'text-emerald-600 dark:text-emerald-400 font-semibold' : 'text-rose-500 font-semibold'}>
                {overview?.hash_chain.valid ? 'Verified Intact' : 'Integrity Warning'}
              </span>
            </div>
          </div>
        </div>
        <button
          onClick={() => onNavigate('dealtrace')}
          className="text-xs font-semibold text-tealx-600 dark:text-tealx-400 flex items-center gap-1 hover:underline"
        >
          Inspect Audit Ledger <ArrowRight className="w-3.5 h-3.5" />
        </button>
      </div>

      {!hasData ? (
        <div className="rounded-xl border border-dashed border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-900 p-10 text-center space-y-3">
          <TwinEmptyIllustration />
          <h2 className="text-base font-semibold">No Negotiation Sessions Recorded Yet</h2>
          <p className="text-xs text-slate-500 dark:text-slate-400 max-w-lg mx-auto">
            All metrics displayed on this Command Center are computed strictly from real backend executions. Launch a live
            negotiation in the Studio or run a BuyerForge simulation to observe live Digital Twin telemetry.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Recent Sessions */}
          <div className="rounded-xl border border-slate-200 dark:border-navy-800 bg-white dark:bg-navy-900 p-5">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-sm font-semibold">Recent Negotiation Activity</h2>
              <button onClick={() => onNavigate('dealtrace')} className="text-xs text-tealx-600 dark:text-tealx-400 hover:underline">
                View all
              </button>
            </div>
            {(overview?.recent_sessions?.length ?? 0) === 0 ? (
              <p className="text-xs text-slate-500">No live studio sessions logged yet.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="text-left text-slate-400 border-b border-slate-200 dark:border-navy-800">
                      <th className="pb-2 font-medium">Session</th>
                      <th className="pb-2 font-medium">Buyer</th>
                      <th className="pb-2 font-medium">Outcome</th>
                      <th className="pb-2 font-medium text-right">Profit</th>
                      <th className="pb-2 font-medium text-right">Latency</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-navy-800">
                    {overview?.recent_sessions.map((s: any) => (
                      <tr key={s.negotiation_id}>
                        <td className="py-2 font-mono">{s.negotiation_id}</td>
                        <td className="py-2 capitalize">{String(s.buyer_style).replace('_', ' ')}</td>
                        <td className="py-2">
                          <span
                            className={`px-2 py-0.5 rounded-full text-[10px] font-medium ${
                              s.ended_reason === 'deal'
                                ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400'
                                : s.status === 'ongoing'
                                  ? 'bg-cyanx-500/15 text-cyanx-600 dark:text-cyanx-400'
                                  : 'bg-slate-200 dark:bg-navy-800 text-slate-600 dark:text-slate-300'
                            }`}
                          >
                            {s.ended_reason || s.status}
                          </span>
                        </td>
                        <td className="py-2 text-right font-mono">₹{(s.realized_profit || 0).toLocaleString()}</td>
                        <td className="py-2 text-right font-mono">{Number(s.avg_latency_ms || 0).toFixed(1)} ms</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* Recent Benchmark Runs */}
          <div className="rounded-xl border border-slate-200 dark:border-navy-800 bg-white dark:bg-navy-900 p-5">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-sm font-semibold">Recorded Benchmark & Arena Runs</h2>
              <button onClick={() => onNavigate('benchmarks')} className="text-xs text-tealx-600 dark:text-tealx-400 hover:underline">
                Open Benchmarks
              </button>
            </div>
            {(overview?.benchmark_runs?.length ?? 0) === 0 ? (
              <p className="text-xs text-slate-500">No batch runs recorded yet.</p>
            ) : (
              <div className="space-y-2.5">
                {overview?.benchmark_runs.slice(0, 6).map((b: any) => (
                  <div
                    key={b.run_id}
                    className="p-3 rounded-lg bg-slate-50 dark:bg-navy-950/60 border border-slate-200/70 dark:border-navy-800 flex items-center justify-between text-xs"
                  >
                    <div>
                      <div className="font-semibold">{b.seller_name}</div>
                      <div className="text-[11px] text-slate-500">
                        Suite: {b.suite_name} · n={b.num_cases} · seed={b.seed}
                      </div>
                    </div>
                    <div className="text-right font-mono">
                      <div className="text-sm font-bold text-tealx-600 dark:text-tealx-400">
                        {Number(b.summary?.score || 0).toFixed(1)} pts
                      </div>
                      <div className="text-[11px] text-slate-500">
                        deals {(Number(b.summary?.deal_rate || 0) * 100).toFixed(0)}% · margin {(Number(b.summary?.margin_kept || 0) * 100).toFixed(0)}%
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}

const KpiCard: React.FC<{
  label: string
  value: string
  sub: string
  icon: React.FC<{ className?: string }>
  accent?: 'teal' | 'cyan' | 'emerald' | 'rose'
}> = ({ label, value, sub, icon: Icon, accent }) => {
  const accentCls =
    accent === 'teal'
      ? 'text-tealx-600 dark:text-tealx-400'
      : accent === 'cyan'
        ? 'text-cyanx-600 dark:text-cyanx-400'
        : accent === 'emerald'
          ? 'text-emerald-600 dark:text-emerald-400'
          : accent === 'rose'
            ? 'text-rose-500'
            : 'text-navy-900 dark:text-white'

  return (
    <div className="rounded-xl border border-slate-200 dark:border-navy-800 bg-white dark:bg-navy-900 p-4 space-y-1.5">
      <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
        <span>{label}</span>
        <Icon className="w-4 h-4 opacity-70" />
      </div>
      <div className={`text-2xl font-bold font-mono tracking-tight ${accentCls}`}>{value}</div>
      <div className="text-[11px] text-slate-500 dark:text-slate-400">{sub}</div>
    </div>
  )
}
