import React from 'react'
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { AlertCircle } from 'lucide-react'
import type { LiveSession } from '../types/api'

interface Props {
  session: LiveSession | null
}

export const MotiveMapPage: React.FC<Props> = ({ session }) => {
  const belief = session?.latest_diagnostics?.belief ?? null
  const trajectory = session?.belief_trajectory ?? []

  if (!session || !belief) {
    return (
      <div className="max-w-5xl mx-auto rounded-xl border border-dashed border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-900 p-12 text-center">
        <h2 className="text-lg font-semibold">MotiveMap Probabilistic Buyer Intelligence</h2>
        <p className="text-xs text-slate-500 mt-2">
          Start and advance a negotiation in Live Studio to observe live Bayesian belief updates and willingness-to-pay intervals.
        </p>
      </div>
    )
  }

  const wtpSeries = trajectory.map((t) => ({
    round: `R${t.round}`,
    low: Math.round(t.wtp_interval.low * 100),
    mode: Math.round(t.wtp_interval.mode * 100),
    high: Math.round(t.wtp_interval.high * 100),
    confidence: Math.round(t.confidence * 100),
  }))

  return (
    <div className="max-w-7xl mx-auto space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">MotiveMap Buyer Intelligence</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Session <span className="font-mono">{session.negotiation_id}</span> · Online Bayesian hypothesis tracking over bargaining behaviour.
          </p>
        </div>
        <div className="flex items-center gap-2 text-[11px] bg-slate-100 dark:bg-navy-900 border border-slate-200 dark:border-navy-700 px-3 py-1.5 rounded-lg">
          <AlertCircle className="w-3.5 h-3.5 text-cyanx-500" />
          Estimates express calibrated epistemic uncertainty — buyer reservations are never assumed known facts.
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Persona Posterior */}
        <div className="lg:col-span-5 rounded-xl border border-slate-200 dark:border-navy-800 bg-white dark:bg-navy-900 p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">Strategy Posterior Probabilities</h2>
            <span className="text-xs font-mono text-tealx-600 dark:text-tealx-400">
              Confidence: {(belief.confidence * 100).toFixed(1)}%
            </span>
          </div>
          <div className="space-y-2.5">
            {Object.entries(belief.behaviour_estimates)
              .sort((a, b) => b[1] - a[1])
              .map(([arch, prob]) => (
                <div key={arch} className="space-y-1">
                  <div className="flex justify-between text-xs">
                    <span className="capitalize font-medium">{arch.replace('_', ' ')}</span>
                    <span className="font-mono">{(prob * 100).toFixed(1)}%</span>
                  </div>
                  <div className="h-2 rounded-full bg-slate-200 dark:bg-navy-800 overflow-hidden">
                    <div className="h-full bg-gradient-to-r from-tealx-500 to-cyanx-400 rounded-full" style={{ width: `${Math.min(100, prob * 100)}%` }} />
                  </div>
                </div>
              ))}
          </div>

          <div className="grid grid-cols-2 gap-3 pt-2 border-t border-slate-200 dark:border-navy-800 text-xs">
            <div>
              <div className="text-[11px] text-slate-500">Concession Velocity</div>
              <div className="font-mono font-bold">{(belief.concession_velocity * 100).toFixed(2)}% / rd</div>
            </div>
            <div>
              <div className="text-[11px] text-slate-500">Infeasibility Risk</div>
              <div className="font-mono font-bold text-amber-500">{(belief.infeasible_prob * 100).toFixed(1)}%</div>
            </div>
            <div>
              <div className="text-[11px] text-slate-500">Est. Buyer Deadline</div>
              <div className="font-mono font-bold">Round {belief.estimated_deadline.toFixed(1)}</div>
            </div>
            <div>
              <div className="text-[11px] text-slate-500">Stubbornness Prob</div>
              <div className="font-mono font-bold">{(belief.stubborn_prob * 100).toFixed(0)}%</div>
            </div>
          </div>
        </div>

        {/* WTP Trajectory + Evidence */}
        <div className="lg:col-span-7 space-y-5">
          <div className="rounded-xl border border-slate-200 dark:border-navy-800 bg-white dark:bg-navy-900 p-5">
            <h2 className="text-sm font-semibold mb-3">Estimated Willingness-to-Pay Uncertainty Band (% List Price)</h2>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={wtpSeries}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                  <XAxis dataKey="round" tick={{ fontSize: 11 }} />
                  <YAxis domain={[40, 105]} tickFormatter={(v) => `${v}%`} tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(val: any) => `${val}%`} />
                  <Area type="monotone" dataKey="high" stroke="#22d3ee" fill="#22d3ee" fillOpacity={0.14} name="Upper 85th" />
                  <Area type="monotone" dataKey="mode" stroke="#14b8a6" fill="#14b8a6" fillOpacity={0.25} name="Posterior Mode" />
                  <Area type="monotone" dataKey="low" stroke="#64748b" fill="#64748b" fillOpacity={0.10} name="Lower 15th" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 dark:border-navy-800 bg-white dark:bg-navy-900 p-5">
            <h2 className="text-sm font-semibold mb-2">Observed Behavioral Evidence</h2>
            <ul className="space-y-1.5 text-xs text-slate-600 dark:text-slate-300">
              {belief.evidence.map((ev, i) => (
                <li key={i} className="flex items-start gap-2">
                  <span className="w-1.5 h-1.5 rounded-full bg-tealx-500 mt-1.5 shrink-0" />
                  <span>{ev}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </div>
  )
}
