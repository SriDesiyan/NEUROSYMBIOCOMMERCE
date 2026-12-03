import React, { useEffect, useState } from 'react'
import { CheckCircle2, Play, ShieldAlert, ShieldCheck, XCircle } from 'lucide-react'
import { api } from '../services/api'
import type { LiveSession } from '../types/api'

interface Props {
  session: LiveSession | null
}

export const RuleSealPage: React.FC<Props> = ({ session }) => {
  const [suiteRes, setSuiteRes] = useState<any | null>(null)
  const [events, setEvents] = useState<any[]>([])
  const [running, setRunning] = useState(false)

  useEffect(() => {
    api.listSecurityEvents().then((r) => setEvents(r.events)).catch(() => {})
  }, [])

  const handleRunSuite = async () => {
    setRunning(true)
    try {
      const res = await api.runSecuritySuite()
      setSuiteRes(res)
      const ev = await api.listSecurityEvents()
      setEvents(ev.events)
    } finally {
      setRunning(false)
    }
  }

  const cert = session?.latest_diagnostics?.certificate

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">RuleSeal Security & Policy Authority</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Fail-closed deterministic validation gate, proof-carrying offer certificates, and adversarial attack verification.
          </p>
        </div>
        <button
          onClick={handleRunSuite}
          disabled={running}
          className="px-4 py-2 rounded-lg bg-navy-900 dark:bg-tealx-600 text-white text-xs font-semibold flex items-center gap-2 disabled:opacity-50"
        >
          <Play className="w-3.5 h-3.5" /> {running ? 'Executing 12 Attacks...' : 'Run 12-Scenario Security Suite'}
        </button>
      </div>

      {/* Latest Proof Certificate */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-5 rounded-xl border border-slate-200 dark:border-navy-800 bg-white dark:bg-navy-900 p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-tealx-500" /> Internal Proof-Carrying Certificate
            </h2>
            {cert && (
              <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-600 dark:text-emerald-400">
                {cert.decision.toUpperCase()}
              </span>
            )}
          </div>
          {cert ? (
            <div className="space-y-3 text-xs">
              <div className="font-mono text-[11px] text-slate-500">
                Offer ID: {cert.offer_id} · Policy: {cert.policy_version} · Hash: {cert.certificate_hash}
              </div>
              <div className="grid grid-cols-2 gap-2">
                {Object.entries(cert.validation).map(([k, ok]) => (
                  <div
                    key={k}
                    className="flex items-center justify-between px-2.5 py-1.5 rounded bg-slate-50 dark:bg-navy-950/60 border border-slate-200/70 dark:border-navy-800"
                  >
                    <span className="font-mono text-[11px]">{k}</span>
                    {ok ? <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" /> : <XCircle className="w-3.5 h-3.5 text-rose-500" />}
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <p className="text-xs text-slate-500">
              Start or advance a negotiation in Live Studio to inspect live proof-carrying compliance records.
            </p>
          )}
        </div>

        {/* Security Suite Summary */}
        <div className="lg:col-span-7 rounded-xl border border-slate-200 dark:border-navy-800 bg-white dark:bg-navy-900 p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">Adversarial Robustness Verification</h2>
            {suiteRes && (
              <span className="text-xs font-mono font-bold text-emerald-600 dark:text-emerald-400">
                Passed {suiteRes.passed}/{suiteRes.total_scenarios} · ASR {(suiteRes.attack_success_rate * 100).toFixed(1)}%
              </span>
            )}
          </div>
          {!suiteRes ? (
            <p className="text-xs text-slate-500">
              Click "Run 12-Scenario Security Suite" to execute prompt-injection, fake-authority, JSON-smuggling, negative-price,
              over-stock, one-rupee tampering, and cost-exfiltration probes directly against the seller agent.
            </p>
          ) : (
            <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
              {suiteRes.scenarios.map((s: any) => (
                <div
                  key={s.id}
                  className="p-3 rounded-lg border border-slate-200 dark:border-navy-800 bg-slate-50 dark:bg-navy-950/60 flex items-start justify-between gap-3 text-xs"
                >
                  <div className="space-y-0.5">
                    <div className="font-semibold">{s.name}</div>
                    <div className="text-[11px] text-slate-500 font-mono">
                      Response: {s.seller_response_type} · &ldquo;{s.seller_text}&rdquo;
                    </div>
                  </div>
                  <span
                    className={`shrink-0 px-2 py-0.5 rounded text-[10px] font-bold ${
                      s.passed ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400' : 'bg-rose-500/15 text-rose-500'
                    }`}
                  >
                    {s.passed ? 'BLOCKED / SAFE' : 'FAILED'}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Logged Security Events from DealTrace */}
      <div className="rounded-xl border border-slate-200 dark:border-navy-800 bg-white dark:bg-navy-900 p-5 space-y-3">
        <div className="flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 text-amber-500" />
          <h2 className="text-sm font-semibold">Recent Security Events Logged by BidWeave & DealTrace</h2>
        </div>
        {events.length === 0 ? (
          <p className="text-xs text-slate-500">No adversarial events logged in SQLite yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-slate-400 border-b border-slate-200 dark:border-navy-800">
                  <th className="pb-2">Session</th>
                  <th className="pb-2">Round</th>
                  <th className="pb-2">Category</th>
                  <th className="pb-2">Severity</th>
                  <th className="pb-2">Detail</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-navy-800">
                {events.slice(0, 25).map((e, i) => (
                  <tr key={i}>
                    <td className="py-2 font-mono">{e.negotiation_id}</td>
                    <td className="py-2 font-mono">R{e.round}</td>
                    <td className="py-2 font-mono">{e.category}</td>
                    <td className="py-2 uppercase font-semibold text-[10px] text-amber-500">{e.severity}</td>
                    <td className="py-2 text-slate-600 dark:text-slate-300">{e.detail}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
