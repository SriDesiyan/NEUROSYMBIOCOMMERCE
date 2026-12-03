import React, { useEffect, useState } from 'react'
import { CheckCircle2, Download, Search, ShieldCheck } from 'lucide-react'
import { api } from '../services/api'

export const DealTracePage: React.FC = () => {
  const [sessions, setSessions] = useState<any[]>([])
  const [query, setQuery] = useState('')
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [traces, setTraces] = useState<any[]>([])
  const [chain, setChain] = useState<any | null>(null)

  const refresh = async () => {
    const [s, c] = await Promise.all([api.listSessions(), api.verifyChain()])
    setSessions(s.sessions)
    setChain(c)
  }

  useEffect(() => {
    refresh().catch(() => {})
  }, [])

  const openSession = async (id: string) => {
    setSelectedId(id)
    const detail = await api.getSessionTraces(id)
    setTraces(detail.traces)
  }

  const filtered = sessions.filter(
    (s) =>
      s.negotiation_id.toLowerCase().includes(query.toLowerCase()) ||
      String(s.buyer_style).toLowerCase().includes(query.toLowerCase())
  )

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">DealTrace Audit & Transaction History</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            SQLite-persisted negotiation replay, explainable decision evidence, and tamper-evident SHA-256 hash chain verification.
          </p>
        </div>
        <div className="flex items-center gap-3">
          {chain && (
            <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-emerald-600 dark:text-emerald-400 text-xs font-medium">
              <CheckCircle2 className="w-3.5 h-3.5" /> Chain {chain.valid ? 'Intact' : 'Broken'} ({chain.entries} entries)
            </span>
          )}
          <a
            href="/api/dealtrace/export/csv"
            download="dealtrace_sessions.csv"
            className="px-3.5 py-1.5 rounded-lg border border-slate-300 dark:border-navy-700 text-xs font-semibold flex items-center gap-1.5 hover:bg-slate-100 dark:hover:bg-navy-800"
          >
            <Download className="w-3.5 h-3.5" /> Export CSV
          </a>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-5 rounded-xl border border-slate-200 dark:border-navy-800 bg-white dark:bg-navy-900 p-4 space-y-3">
          <div className="relative">
            <Search className="w-3.5 h-3.5 absolute left-3 top-2.5 text-slate-400" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Filter by session ID or buyer..."
              className="w-full pl-8 pr-3 py-1.5 rounded-lg border border-slate-300 dark:border-navy-700 bg-slate-50 dark:bg-navy-950 text-xs"
            />
          </div>
          <div className="space-y-2 max-h-[500px] overflow-y-auto">
            {filtered.length === 0 ? (
              <p className="text-xs text-slate-500 p-3">No recorded sessions match filter.</p>
            ) : (
              filtered.map((s) => (
                <button
                  key={s.negotiation_id}
                  onClick={() => openSession(s.negotiation_id)}
                  className={`w-full text-left p-3 rounded-lg border text-xs transition-colors ${
                    selectedId === s.negotiation_id
                      ? 'border-tealx-500 bg-tealx-500/10'
                      : 'border-slate-200 dark:border-navy-800 hover:bg-slate-50 dark:hover:bg-navy-800/60'
                  }`}
                >
                  <div className="flex justify-between font-semibold">
                    <span className="font-mono">{s.negotiation_id}</span>
                    <span>{s.ended_reason || s.status}</span>
                  </div>
                  <div className="text-[11px] text-slate-500 flex justify-between mt-1">
                    <span className="capitalize">{String(s.buyer_style).replace('_', ' ')} · {s.rounds} rds</span>
                    <span className="font-mono">Profit ₹{(s.realized_profit || 0).toLocaleString()}</span>
                  </div>
                </button>
              ))
            )}
          </div>
        </div>

        <div className="lg:col-span-7 rounded-xl border border-slate-200 dark:border-navy-800 bg-white dark:bg-navy-900 p-5 space-y-4">
          <h2 className="text-sm font-semibold">Turn-by-Turn Decision Replay & Hash Proof</h2>
          {!selectedId ? (
            <p className="text-xs text-slate-500">Select a session from the left ledger to inspect cryptographic trace entries.</p>
          ) : traces.length === 0 ? (
            <p className="text-xs text-slate-500">No turn traces logged for {selectedId} yet.</p>
          ) : (
            <div className="space-y-3 max-h-[500px] overflow-y-auto pr-1">
              {traces.map((t) => (
                <div
                  key={t.id}
                  className="p-3.5 rounded-lg border border-slate-200 dark:border-navy-800 bg-slate-50 dark:bg-navy-950/60 space-y-2 text-xs"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-bold text-tealx-600 dark:text-tealx-400">
                      Round {t.round} · {t.selected_action?.type?.toUpperCase()}
                    </span>
                    <span className="font-mono text-[10px] text-slate-400">
                      {Number(t.latency_ms).toFixed(1)} ms · hash {String(t.entry_hash).slice(0, 12)}...
                    </span>
                  </div>
                  <div className="text-[11px] text-slate-600 dark:text-slate-300">
                    <strong>Buyer:</strong> {t.buyer_message?.text || '(structured bid)'}
                  </div>
                  <div className="text-[11px] text-slate-600 dark:text-slate-300">
                    <strong>Seller:</strong> {t.selected_action?.text}
                  </div>
                  <div className="flex items-center gap-3 text-[10px] font-mono text-slate-500">
                    <span className="inline-flex items-center gap-1 text-emerald-600 dark:text-emerald-400">
                      <ShieldCheck className="w-3 h-3" /> {t.certificate?.decision}
                    </span>
                    <span>Offer ID: {t.certificate?.offer_id}</span>
                    <span>Security Events: {(t.security_events || []).length}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
