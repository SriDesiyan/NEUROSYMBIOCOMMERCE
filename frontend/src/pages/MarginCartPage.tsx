import React, { useState } from 'react'
import { Layers, Sparkles } from 'lucide-react'
import { api } from '../services/api'
import type { LiveSession, StoreProduct } from '../types/api'

interface Props {
  products: StoreProduct[]
  session: LiveSession | null
}

export const MarginCartPage: React.FC<Props> = ({ products, session }) => {
  const inStock = products.filter((p) => p.stock > 0)
  const [anchorSku, setAnchorSku] = useState<string>('S073')
  const [budget, setBudget] = useState<string>('4500')
  const [bundles, setBundles] = useState<any[]>([])
  const [loadingBundles, setLoadingBundles] = useState(false)

  const handleRecommend = async () => {
    setLoadingBundles(true)
    try {
      const res = await api.recommendBundles({
        anchor_skus: [anchorSku],
        buyer_budget: Number(budget) || undefined,
        max_bundle_items: 3,
      })
      setBundles(res.bundles)
    } finally {
      setLoadingBundles(false)
    }
  }

  const candidates = session?.latest_diagnostics?.candidates ?? []
  const selectedId = session?.latest_diagnostics?.selected_action?.action_id

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">MarginPilot & CartLoom Optimizer</h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Authorized seller-side economics (confidential cost & floor visibility), candidate utility ranking, and Google OR-Tools CP-SAT bundle synthesis.
        </p>
      </div>

      {/* MarginPilot Candidates */}
      <div className="rounded-xl border border-slate-200 dark:border-navy-800 bg-white dark:bg-navy-900 p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold">MarginPilot Candidate Strategy Ranking</h2>
          {session && (
            <span className="text-xs font-mono text-slate-500">
              Cost: ₹{session.total_cost.toLocaleString()} · Floor: ₹{session.total_floor.toLocaleString()} · List: ₹{session.total_list_price.toLocaleString()}
            </span>
          )}
        </div>
        {candidates.length === 0 ? (
          <p className="text-xs text-slate-500">
            Advance a negotiation round in Live Studio to compare policy-verified candidate prices and expected utilities.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-slate-400 border-b border-slate-200 dark:border-navy-800">
                  <th className="pb-2">Candidate Strategy</th>
                  <th className="pb-2 text-right">Offer ₹</th>
                  <th className="pb-2 text-right">Profit ₹</th>
                  <th className="pb-2 text-right">Margin %</th>
                  <th className="pb-2 text-right">Discount %</th>
                  <th className="pb-2 text-right">P(Accept)</th>
                  <th className="pb-2 text-right">E[Profit]</th>
                  <th className="pb-2 text-right">Utility</th>
                  <th className="pb-2 pl-3">Rationale</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-navy-800">
                {candidates.map((c) => {
                  const isWinner = c.action_id === selectedId
                  return (
                    <tr key={c.action_id} className={isWinner ? 'bg-tealx-500/10 font-medium' : ''}>
                      <td className="py-2.5 pr-2">
                        <span className="font-semibold">{c.label}</span>
                        {isWinner && (
                          <span className="ml-2 text-[10px] px-1.5 py-0.5 rounded bg-tealx-600 text-white">SELECTED</span>
                        )}
                      </td>
                      <td className="py-2.5 text-right font-mono">₹{c.total_price.toLocaleString()}</td>
                      <td className="py-2.5 text-right font-mono text-emerald-600 dark:text-emerald-400">
                        ₹{(c.profit ?? 0).toLocaleString()}
                      </td>
                      <td className="py-2.5 text-right font-mono">{(c.margin_pct ?? 0).toFixed(1)}%</td>
                      <td className="py-2.5 text-right font-mono">{c.discount_pct.toFixed(1)}%</td>
                      <td className="py-2.5 text-right font-mono">{(c.accept_prob * 100).toFixed(1)}%</td>
                      <td className="py-2.5 text-right font-mono">₹{(c.expected_profit ?? 0).toFixed(0)}</td>
                      <td className="py-2.5 text-right font-mono font-bold text-tealx-600 dark:text-tealx-400">
                        {c.utility_score.toFixed(4)}
                      </td>
                      <td className="py-2.5 pl-3 text-[11px] text-slate-500 dark:text-slate-400">{c.explanation}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* CartLoom OR-Tools CP-SAT Bundle Lab */}
      <div className="rounded-xl border border-slate-200 dark:border-navy-800 bg-white dark:bg-navy-900 p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Layers className="w-4 h-4 text-tealx-500" />
            <h2 className="text-sm font-semibold">CartLoom Constrained Bundle Lab (OR-Tools CP-SAT)</h2>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={anchorSku}
              onChange={(e) => setAnchorSku(e.target.value)}
              className="rounded-lg border border-slate-300 dark:border-navy-700 bg-slate-50 dark:bg-navy-950 px-2.5 py-1.5 text-xs"
            >
              {inStock.slice(0, 40).map((p) => (
                <option key={p.sku} value={p.sku}>
                  {p.sku} · {p.name} ({p.category}, ₹{p.price})
                </option>
              ))}
            </select>
            <input
              type="number"
              value={budget}
              onChange={(e) => setBudget(e.target.value)}
              placeholder="Buyer Budget ₹"
              className="w-32 rounded-lg border border-slate-300 dark:border-navy-700 bg-slate-50 dark:bg-navy-950 px-2.5 py-1.5 text-xs font-mono"
            />
            <button
              onClick={handleRecommend}
              disabled={loadingBundles}
              className="px-3.5 py-1.5 rounded-lg bg-navy-900 dark:bg-tealx-600 text-white text-xs font-semibold flex items-center gap-1.5"
            >
              <Sparkles className="w-3.5 h-3.5" /> {loadingBundles ? 'Solving...' : 'Optimize Bundles'}
            </button>
          </div>
        </div>

        {bundles.length === 0 ? (
          <p className="text-xs text-slate-500">
            Select an anchor SKU and budget cap, then click Optimize Bundles to solve a constrained multi-category bundle via CP-SAT.
          </p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {bundles.map((b, idx) => (
              <div key={idx} className="rounded-lg border border-slate-200 dark:border-navy-800 bg-slate-50 dark:bg-navy-950/60 p-4 space-y-2.5">
                <div className="flex items-center justify-between">
                  <div className="text-xs font-bold">{b.label}</div>
                  <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-cyanx-500/15 text-cyanx-600 dark:text-cyanx-400">
                    {b.solver}
                  </span>
                </div>
                <div className="space-y-1 text-xs">
                  {b.items.map((it: any) => {
                    const p = products.find((x) => x.sku === it.sku)
                    return (
                      <div key={it.sku} className="flex justify-between">
                        <span>
                          {it.qty}× {p?.name || it.sku} <span className="text-slate-400 font-mono">({it.sku})</span>
                        </span>
                        <span className="font-mono font-semibold">₹{it.unit_price.toLocaleString()}</span>
                      </div>
                    )
                  })}
                </div>
                <div className="pt-2 border-t border-slate-200 dark:border-navy-800 grid grid-cols-4 gap-2 text-[11px] font-mono">
                  <div>Total: ₹{b.total_price.toLocaleString()}</div>
                  <div className="text-emerald-600 dark:text-emerald-400">Profit: ₹{b.profit.toLocaleString()}</div>
                  <div>Margin: {b.margin_pct}%</div>
                  <div>Disc: {b.discount_pct}%</div>
                </div>
                <p className="text-[11px] text-slate-500">{b.rationale}</p>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
