import React, { useState } from 'react'
import { Lock, Save, Search } from 'lucide-react'
import { api } from '../services/api'
import type { HealthInfo, PolicyConfig, StoreProduct } from '../types/api'

interface Props {
  products: StoreProduct[]
  policy: PolicyConfig | null
  health: HealthInfo | null
  onRefresh: () => void
}

export const StoreConfigPage: React.FC<Props> = ({ products, policy, health, onRefresh }) => {
  const [filter, setFilter] = useState('')
  const [catFilter, setCatFilter] = useState('all')
  const [mode, setMode] = useState(health?.runtime_settings.mode || 'simulation')
  const [sims, setSims] = useState(health?.runtime_settings.mcts_simulations || 96)
  const [budgetMs, setBudgetMs] = useState(health?.runtime_settings.decision_budget_ms || 350)
  const [statusMsg, setStatusMsg] = useState<string | null>(null)

  const categories = ['all', ...Array.from(new Set(products.map((p) => p.category))).sort()]
  const visible = products.filter(
    (p) =>
      (catFilter === 'all' || p.category === catFilter) &&
      (p.sku.toLowerCase().includes(filter.toLowerCase()) ||
        p.name.toLowerCase().includes(filter.toLowerCase()) ||
        p.brand.toLowerCase().includes(filter.toLowerCase()))
  )

  const handleSaveSettings = async () => {
    const res = await api.updateSettings({
      mode,
      mcts_simulations: sims,
      decision_budget_ms: budgetMs,
    })
    setStatusMsg(res.updated ? 'Runtime settings updated.' : res.reason || 'Locked in read-only mode.')
    onRefresh()
  }

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Store Catalog & Configuration</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Official 100-SKU catalog (read-only protected), policy margin floors, and simulation budget configuration.
          </p>
        </div>
        <span className="inline-flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-lg bg-slate-100 dark:bg-navy-900 border border-slate-200 dark:border-navy-700">
          <Lock className="w-3.5 h-3.5 text-tealx-500" /> Official store.csv & policy.json are strictly read-only
        </span>
      </div>

      {/* Policy + Simulation Controls */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-6 rounded-xl border border-slate-200 dark:border-navy-800 bg-white dark:bg-navy-900 p-5 space-y-3">
          <h2 className="text-sm font-semibold">Official Commercial Policy (`policy.json`)</h2>
          {policy && (
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 text-xs">
              <div className="p-2.5 rounded bg-slate-50 dark:bg-navy-950/60">
                <div className="text-[10px] text-slate-500">Max Discount</div>
                <div className="font-mono font-bold">{(policy.max_discount * 100).toFixed(0)}%</div>
              </div>
              <div className="p-2.5 rounded bg-slate-50 dark:bg-navy-950/60">
                <div className="text-[10px] text-slate-500">Max Rounds</div>
                <div className="font-mono font-bold">{policy.max_rounds}</div>
              </div>
              {Object.entries(policy.min_margin).map(([cat, m]) => (
                <div key={cat} className="p-2.5 rounded bg-slate-50 dark:bg-navy-950/60">
                  <div className="text-[10px] text-slate-500 capitalize">{cat} Min Margin</div>
                  <div className="font-mono font-bold">{(m * 100).toFixed(0)}%</div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="lg:col-span-6 rounded-xl border border-slate-200 dark:border-navy-800 bg-white dark:bg-navy-900 p-5 space-y-3">
          <h2 className="text-sm font-semibold">Engine Runtime & Search Budget</h2>
          <div className="grid grid-cols-3 gap-3 text-xs">
            <div className="space-y-1">
              <label className="text-[11px] text-slate-500">Operating Mode</label>
              <select
                value={mode}
                onChange={(e) => setMode(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-navy-700 bg-slate-50 dark:bg-navy-950 px-2.5 py-1.5"
              >
                <option value="simulation">Simulation Mode</option>
                <option value="official_readonly">Official Read-Only</option>
              </select>
            </div>
            <div className="space-y-1">
              <label className="text-[11px] text-slate-500">MCTS Simulations</label>
              <input
                type="number"
                min={16}
                max={400}
                value={sims}
                onChange={(e) => setSims(Number(e.target.value) || 96)}
                className="w-full rounded-lg border border-slate-300 dark:border-navy-700 bg-slate-50 dark:bg-navy-950 px-2.5 py-1.5 font-mono"
              />
            </div>
            <div className="space-y-1">
              <label className="text-[11px] text-slate-500">Decision Budget (ms)</label>
              <input
                type="number"
                min={25}
                max={2000}
                value={budgetMs}
                onChange={(e) => setBudgetMs(Number(e.target.value) || 350)}
                className="w-full rounded-lg border border-slate-300 dark:border-navy-700 bg-slate-50 dark:bg-navy-950 px-2.5 py-1.5 font-mono"
              />
            </div>
          </div>
          <div className="flex items-center justify-between pt-2">
            <span className="text-xs text-tealx-600 dark:text-tealx-400">{statusMsg || ''}</span>
            <button
              onClick={handleSaveSettings}
              className="px-3.5 py-1.5 rounded-lg bg-navy-900 dark:bg-tealx-600 text-white text-xs font-semibold flex items-center gap-1.5"
            >
              <Save className="w-3.5 h-3.5" /> Apply Configuration
            </button>
          </div>
        </div>
      </div>

      {/* Store Table */}
      <div className="rounded-xl border border-slate-200 dark:border-navy-800 bg-white dark:bg-navy-900 p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-sm font-semibold">Store Inventory ({visible.length} SKUs shown)</h2>
          <div className="flex items-center gap-2">
            <select
              value={catFilter}
              onChange={(e) => setCatFilter(e.target.value)}
              className="rounded-lg border border-slate-300 dark:border-navy-700 bg-slate-50 dark:bg-navy-950 px-2.5 py-1.5 text-xs capitalize"
            >
              {categories.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
            <div className="relative">
              <Search className="w-3.5 h-3.5 absolute left-2.5 top-2 text-slate-400" />
              <input
                type="text"
                value={filter}
                onChange={(e) => setFilter(e.target.value)}
                placeholder="Search SKU, name, brand..."
                className="pl-8 pr-3 py-1.5 rounded-lg border border-slate-300 dark:border-navy-700 bg-slate-50 dark:bg-navy-950 text-xs"
              />
            </div>
          </div>
        </div>

        <div className="overflow-x-auto max-h-[420px]">
          <table className="w-full text-xs">
            <thead className="sticky top-0 bg-white dark:bg-navy-900">
              <tr className="text-left text-slate-400 border-b border-slate-200 dark:border-navy-800">
                <th className="pb-2">SKU</th>
                <th className="pb-2">Product</th>
                <th className="pb-2">Category</th>
                <th className="pb-2 text-right">List ₹</th>
                <th className="pb-2 text-right">Cost ₹ (Private)</th>
                <th className="pb-2 text-right">RuleSeal Floor ₹</th>
                <th className="pb-2 text-right">Stock</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-navy-800">
              {visible.map((p) => (
                <tr key={p.sku} className={p.stock === 0 ? 'opacity-60' : ''}>
                  <td className="py-2 font-mono">{p.sku}</td>
                  <td className="py-2 font-medium">{p.name}</td>
                  <td className="py-2 capitalize text-slate-500">{p.category}</td>
                  <td className="py-2 text-right font-mono">₹{p.price.toLocaleString()}</td>
                  <td className="py-2 text-right font-mono text-slate-500">₹{p.cost.toLocaleString()}</td>
                  <td className="py-2 text-right font-mono text-tealx-600 dark:text-tealx-400">₹{p.floor_price.toLocaleString()}</td>
                  <td className="py-2 text-right font-mono">
                    {p.stock === 0 ? <span className="text-rose-500 font-bold">OUT (0)</span> : p.stock}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
