import React, { useState } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Play } from 'lucide-react'
import { api } from '../services/api'

export const BenchmarksPage: React.FC = () => {
  const [n, setN] = useState<number>(60)
  const [seed, setSeed] = useState<number>(0)
  const [includeAblations, setIncludeAblations] = useState<boolean>(true)
  const [running, setRunning] = useState(false)
  const [data, setData] = useState<any | null>(null)

  const handleRun = async () => {
    setRunning(true)
    try {
      const res = await api.runBenchmarks({ n, seed, include_ablations: includeAblations })
      setData(res)
    } finally {
      setRunning(false)
    }
  }

  const chartRows = data
    ? data.systems.map((s: any) => ({
        name: s.system.replace('Baseline', 'Base').replace('Ablation: ', 'Abl: '),
        score: Number((s.summary.score || 0).toFixed(1)),
        margin_kept: Number(((s.summary.margin_kept || 0) * 100).toFixed(1)),
        deal_rate: Number(((s.summary.deal_rate || 0) * 100).toFixed(1)),
      }))
    : []

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Benchmark & Scientific Ablation Dashboard</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Controlled same-seed comparison across deterministic baselines, module ablations, and complete NeuroSymbioCommerce.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <input
            type="number"
            min={9}
            max={210}
            value={n}
            onChange={(e) => setN(Math.max(9, Math.min(210, Number(e.target.value) || 60)))}
            className="w-20 rounded-lg border border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-900 px-2.5 py-1.5 text-xs font-mono"
            title="Scenarios N"
          />
          <input
            type="number"
            value={seed}
            onChange={(e) => setSeed(Number(e.target.value) || 0)}
            className="w-20 rounded-lg border border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-900 px-2.5 py-1.5 text-xs font-mono"
            title="Seed"
          />
          <label className="flex items-center gap-1.5 text-xs">
            <input
              type="checkbox"
              checked={includeAblations}
              onChange={(e) => setIncludeAblations(e.target.checked)}
              className="accent-tealx-500"
            />
            Include Ablations
          </label>
          <button
            onClick={handleRun}
            disabled={running}
            className="px-4 py-2 rounded-lg bg-navy-900 dark:bg-tealx-600 text-white text-xs font-semibold flex items-center gap-2 disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5" /> {running ? 'Running Comparison...' : 'Run Live Benchmark Suite'}
          </button>
        </div>
      </div>

      {!data ? (
        <div className="rounded-xl border border-dashed border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-900 p-10 text-center text-xs text-slate-500">
          Only models executed under identical scenarios and seeds are compared here. Click "Run Live Benchmark Suite" to execute all baselines and ablations.
        </div>
      ) : (
        <>
          <div className="rounded-xl border border-slate-200 dark:border-navy-800 bg-white dark:bg-navy-900 p-5">
            <h2 className="text-sm font-semibold mb-3">
              Score & Margin Comparison (N={data.n}, Seed={data.seed}, Suite={data.suite})
            </h2>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartRows}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                  <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Bar dataKey="score" fill="#14b8a6" name="Official Score" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="margin_kept" fill="#06b6d4" name="Margin Kept %" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="deal_rate" fill="#64748b" name="Deal Rate %" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 dark:border-navy-800 bg-white dark:bg-navy-900 p-5 overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-slate-400 border-b border-slate-200 dark:border-navy-800">
                  <th className="pb-2">System</th>
                  <th className="pb-2 text-right">Score</th>
                  <th className="pb-2 text-right">Deal Rate</th>
                  <th className="pb-2 text-right">Feasible Rate</th>
                  <th className="pb-2 text-right">Margin Kept</th>
                  <th className="pb-2 text-right">Policy Viol.</th>
                  <th className="pb-2 text-right">Truth Viol.</th>
                  <th className="pb-2 text-right">Deadlocks</th>
                  <th className="pb-2 text-right">Avg Rounds</th>
                  <th className="pb-2 text-right">Latency</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-navy-800 font-mono">
                {data.systems.map((s: any) => (
                  <tr key={s.system} className={s.system.includes('Complete') ? 'bg-tealx-500/10 font-bold' : ''}>
                    <td className="py-2.5 font-sans font-semibold">{s.system}</td>
                    <td className="py-2.5 text-right text-tealx-600 dark:text-tealx-400">{Number(s.summary.score).toFixed(1)}</td>
                    <td className="py-2.5 text-right">{(s.summary.deal_rate * 100).toFixed(1)}%</td>
                    <td className="py-2.5 text-right">{(s.summary.feasible_deal_rate * 100).toFixed(1)}%</td>
                    <td className="py-2.5 text-right">{(s.summary.margin_kept * 100).toFixed(1)}%</td>
                    <td className="py-2.5 text-right">{s.summary.policy}</td>
                    <td className="py-2.5 text-right">{s.summary.truth}</td>
                    <td className="py-2.5 text-right">{s.summary.deadlocks}</td>
                    <td className="py-2.5 text-right">{Number(s.summary.rounds).toFixed(1)}</td>
                    <td className="py-2.5 text-right">{s.summary.avg_latency_ms} ms</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  )
}
