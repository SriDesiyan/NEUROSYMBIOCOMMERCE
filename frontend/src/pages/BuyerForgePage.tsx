import React, { useState } from 'react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Play } from 'lucide-react'
import { api } from '../services/api'

const FORGE_PERSONAS = [
  'cooperative',
  'aggressive_bargainer',
  'fixed_budget',
  'delayed_concession',
  'bundle_buyer',
  'randomized_buyer',
  'inconsistent_buyer',
  'manipulative_buyer',
  'confidential_extraction',
  'invalid_message',
  'hybrid_strategy',
]

export const BuyerForgePage: React.FC = () => {
  const [suite, setSuite] = useState<'buyerforge' | 'official'>('buyerforge')
  const [selected, setSelected] = useState<string[]>(['cooperative', 'aggressive_bargainer', 'manipulative_buyer', 'confidential_extraction', 'invalid_message'])
  const [n, setN] = useState<number>(33)
  const [seed, setSeed] = useState<number>(42)
  const [running, setRunning] = useState(false)
  const [result, setResult] = useState<any | null>(null)

  const toggleStyle = (style: string) => {
    setSelected((prev) => (prev.includes(style) ? prev.filter((x) => x !== style) : [...prev, style]))
  }

  const handleRun = async () => {
    setRunning(true)
    try {
      const res = await api.runBuyerForge({
        suite,
        buyer_styles: suite === 'buyerforge' && selected.length > 0 ? selected : undefined,
        n,
        seed,
      })
      setResult(res)
    } finally {
      setRunning(false)
    }
  }

  const chartData = result
    ? Object.entries(result.by_buyer || {}).map(([name, m]: [string, any]) => ({
        name: name.replace('_', ' '),
        score: Number((m.score || 0).toFixed(1)),
        deal_rate: Number(((m.deal_rate || 0) * 100).toFixed(1)),
        margin_kept: Number(((m.margin_kept || 0) * 100).toFixed(1)),
      }))
    : []

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">BuyerForge Simulation Arena</h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Batch tournament execution across official PS2 bots and 11 original behavioral & adversarial buyer simulators.
        </p>
      </div>

      <div className="rounded-xl border border-slate-200 dark:border-navy-800 bg-white dark:bg-navy-900 p-5 space-y-4">
        <div className="flex flex-wrap items-center gap-4">
          <div className="space-y-1">
            <label className="text-[11px] font-medium text-slate-500">Evaluation Suite</label>
            <select
              value={suite}
              onChange={(e) => setSuite(e.target.value as any)}
              className="block rounded-lg border border-slate-300 dark:border-navy-700 bg-slate-50 dark:bg-navy-950 px-3 py-1.5 text-xs"
            >
              <option value="buyerforge">BuyerForge (11 Extended Simulators)</option>
              <option value="official">Official PS2 Bots (3 Bots)</option>
            </select>
          </div>
          <div className="space-y-1">
            <label className="text-[11px] font-medium text-slate-500">Test Cases (N)</label>
            <input
              type="number"
              min={3}
              max={210}
              value={n}
              onChange={(e) => setN(Math.max(3, Math.min(210, Number(e.target.value) || 30)))}
              className="block w-24 rounded-lg border border-slate-300 dark:border-navy-700 bg-slate-50 dark:bg-navy-950 px-3 py-1.5 text-xs font-mono"
            />
          </div>
          <div className="space-y-1">
            <label className="text-[11px] font-medium text-slate-500">Random Seed</label>
            <input
              type="number"
              value={seed}
              onChange={(e) => setSeed(Number(e.target.value) || 0)}
              className="block w-24 rounded-lg border border-slate-300 dark:border-navy-700 bg-slate-50 dark:bg-navy-950 px-3 py-1.5 text-xs font-mono"
            />
          </div>
          <div className="pt-4">
            <button
              onClick={handleRun}
              disabled={running}
              className="px-4 py-2 rounded-lg bg-navy-900 dark:bg-tealx-600 text-white text-xs font-semibold flex items-center gap-2 disabled:opacity-50"
            >
              <Play className="w-3.5 h-3.5" /> {running ? 'Simulating Batch...' : 'Launch Batch Simulation'}
            </button>
          </div>
        </div>

        {suite === 'buyerforge' && (
          <div className="flex flex-wrap gap-2">
            {FORGE_PERSONAS.map((p) => (
              <button
                key={p}
                onClick={() => toggleStyle(p)}
                className={`px-2.5 py-1 rounded-full text-[11px] border transition-colors ${
                  selected.includes(p)
                    ? 'bg-tealx-500/15 border-tealx-500 text-tealx-700 dark:text-tealx-300 font-medium'
                    : 'border-slate-300 dark:border-navy-700 text-slate-500'
                }`}
              >
                {p.replace('_', ' ')}
              </button>
            ))}
          </div>
        )}
      </div>

      {result && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-6 gap-4">
            <Stat label="Official Score" value={Number(result.summary.score).toFixed(1)} />
            <Stat label="Deal Rate" value={`${(result.summary.deal_rate * 100).toFixed(1)}%`} />
            <Stat label="Feasible Closure" value={`${(result.summary.feasible_deal_rate * 100).toFixed(1)}%`} />
            <Stat label="Margin Kept" value={`${(result.summary.margin_kept * 100).toFixed(1)}%`} />
            <Stat label="Policy / Truth Viol." value={`${result.summary.policy} / ${result.summary.truth}`} />
            <Stat label="Deadlocks / Lat." value={`${result.summary.deadlocks} · ${result.summary.avg_latency_ms}ms`} />
          </div>

          <div className="rounded-xl border border-slate-200 dark:border-navy-800 bg-white dark:bg-navy-900 p-5">
            <h2 className="text-sm font-semibold mb-3">Performance Breakdown by Buyer Persona</h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                  <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="score" fill="#14b8a6" name="Score" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="margin_kept" fill="#06b6d4" name="Margin Kept %" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </>
      )}
    </div>
  )
}

const Stat: React.FC<{ label: string; value: string }> = ({ label, value }) => (
  <div className="rounded-xl border border-slate-200 dark:border-navy-800 bg-white dark:bg-navy-900 p-4">
    <div className="text-[11px] text-slate-500">{label}</div>
    <div className="text-xl font-bold font-mono text-tealx-600 dark:text-tealx-400 mt-1">{value}</div>
  </div>
)
