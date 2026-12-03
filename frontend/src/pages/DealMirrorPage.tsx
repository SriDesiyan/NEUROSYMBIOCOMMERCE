import React, { useMemo, useState } from 'react'
import {
  Background,
  Controls,
  Edge,
  Node,
  ReactFlow,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { CartesianGrid, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from 'recharts'
import { Info } from 'lucide-react'
import type { LiveSession, TwinNodeData } from '../types/api'
import { TwinEmptyIllustration } from '../components/BrandMark'

interface Props {
  session: LiveSession | null
}

export const DealMirrorPage: React.FC<Props> = ({ session }) => {
  const snapshot = session?.latest_diagnostics?.twin_snapshot ?? null
  const [selectedNode, setSelectedNode] = useState<TwinNodeData | null>(null)

  const { flowNodes, flowEdges } = useMemo(() => {
    if (!snapshot || !snapshot.nodes.length) {
      return { flowNodes: [] as Node[], flowEdges: [] as Edge[] }
    }

    const byKindOrder = {
      observed: 0,
      current_state: 1,
      selected_candidate: 2,
      simulated_candidate: 2,
      pruned_invalid: 2,
      predicted_outcome: 3,
    }
    const buckets: Record<number, TwinNodeData[]> = { 0: [], 1: [], 2: [], 3: [] }
    for (const n of snapshot.nodes) {
      const col = byKindOrder[n.kind] ?? 2
      buckets[col].push(n)
    }

    const builtNodes: Node[] = []
    for (const [colStr, list] of Object.entries(buckets)) {
      const col = Number(colStr)
      list.forEach((n, idx) => {
        const yOffset = (idx - (list.length - 1) / 2) * 95 + 240
        const styleMap: Record<string, React.CSSProperties> = {
          observed: { background: '#1e293b', color: '#e2e8f0', border: '1px solid #475569' },
          current_state: { background: '#0b1526', color: '#22d3ee', border: '2px solid #06b6d4' },
          selected_candidate: { background: '#0f766e', color: '#ffffff', border: '2px solid #2dd4bf' },
          simulated_candidate: { background: '#112038', color: '#cbd5e1', border: '1px dashed #38bdf8' },
          pruned_invalid: { background: '#450a0a', color: '#fecaca', border: '1px solid #ef4444' },
          predicted_outcome: { background: '#0f172a', color: '#94a3b8', border: '1px dashed #475569' },
        }
        builtNodes.push({
          id: n.id,
          position: { x: col * 290 + 30, y: yOffset },
          data: {
            label: (
              <div className="text-left space-y-0.5">
                <div className="text-[11px] font-semibold leading-tight">{n.label}</div>
                {n.visit_count !== undefined && (
                  <div className="text-[10px] font-mono opacity-80">
                    visits={n.visit_count} {n.accept_prob !== undefined ? `· P=${(n.accept_prob * 100).toFixed(0)}%` : ''}
                  </div>
                )}
              </div>
            ),
          },
          style: {
            ...styleMap[n.kind],
            borderRadius: 10,
            padding: '8px 12px',
            width: 230,
            fontSize: 11,
          },
        })
      })
    }

    const builtEdges: Edge[] = snapshot.edges.map((e) => ({
      id: e.id,
      source: e.source,
      target: e.target,
      label: e.label,
      animated: e.kind === 'selected',
      style: {
        stroke:
          e.kind === 'selected'
            ? '#14b8a6'
            : e.kind === 'pruned'
              ? '#ef4444'
              : e.kind === 'observed'
                ? '#64748b'
                : '#38bdf8',
        strokeWidth: e.kind === 'selected' ? 2.5 : 1.5,
        strokeDasharray: e.kind === 'simulated' ? '5 5' : undefined,
      },
      labelStyle: { fontSize: 10, fill: '#94a3b8' },
    }))

    return { flowNodes: builtNodes, flowEdges: builtEdges }
  }, [snapshot])

  if (!snapshot) {
    return (
      <div className="max-w-6xl mx-auto rounded-xl border border-dashed border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-900 p-12 text-center space-y-3">
        <TwinEmptyIllustration />
        <h2 className="text-lg font-semibold">DealMirror Negotiation Digital Twin</h2>
        <p className="text-xs text-slate-500 max-w-lg mx-auto">
          Start and advance a negotiation in Live Studio to visualize real PUCT MCTS counterfactual search branches,
          RuleSeal-pruned invalid actions, and profit-vs-acceptance Pareto trade-offs.
        </p>
      </div>
    )
  }

  return (
    <div className="max-w-7xl mx-auto space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">DealMirror Negotiation Digital Twin</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Session <span className="font-mono">{snapshot.negotiation_id}</span> · Round {snapshot.round} ·{' '}
            {snapshot.simulations_run} bounded MCTS rollouts in {snapshot.decision_latency_ms} ms
          </p>
        </div>
        <div className="flex items-center gap-2 text-[11px] bg-cyanx-500/10 border border-cyanx-500/30 text-cyanx-700 dark:text-cyanx-300 px-3 py-1.5 rounded-lg">
          <Info className="w-3.5 h-3.5 shrink-0" />
          {snapshot.disclaimer}
        </div>
      </div>

      {/* Legend */}
      <div className="flex flex-wrap gap-4 text-[11px] text-slate-600 dark:text-slate-300">
        <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded bg-slate-700 inline-block" /> Observed History</span>
        <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded bg-tealx-600 inline-block" /> Selected Optimal Strategy</span>
        <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded border border-dashed border-sky-400 inline-block" /> Simulated Counterfactual Future</span>
        <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded bg-rose-900 border border-rose-500 inline-block" /> RuleSeal Pruned (Invalid)</span>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-8 h-[500px] rounded-xl border border-slate-200 dark:border-navy-800 bg-navy-950 overflow-hidden">
          <ReactFlow
            nodes={flowNodes}
            edges={flowEdges}
            fitView
            onNodeClick={(_, node) => {
              const found = snapshot.nodes.find((n) => n.id === node.id) || null
              setSelectedNode(found)
            }}
          >
            <Background color="#1e293b" gap={20} />
            <Controls />
          </ReactFlow>
        </div>

        {/* Node Inspector + Trade-off Chart */}
        <div className="lg:col-span-4 space-y-4">
          <div className="rounded-xl border border-slate-200 dark:border-navy-800 bg-white dark:bg-navy-900 p-4 space-y-2.5">
            <h2 className="text-sm font-semibold">Selected Tree Node Inspector</h2>
            {selectedNode ? (
              <div className="space-y-2 text-xs">
                <div className="font-semibold text-tealx-600 dark:text-tealx-400">{selectedNode.label}</div>
                <div className="grid grid-cols-2 gap-2 font-mono text-[11px]">
                  <div>Type: {selectedNode.kind}</div>
                  <div>Visits: {selectedNode.visit_count ?? 0}</div>
                  <div>P(Accept): {((selectedNode.accept_prob ?? 0) * 100).toFixed(1)}%</div>
                  <div>Utility: {(selectedNode.utility_score ?? 0).toFixed(4)}</div>
                  <div>E[Profit]: ₹{(selectedNode.expected_profit ?? 0).toFixed(0)}</div>
                  <div>Std Uncertainty: {(selectedNode.uncertainty ?? 0).toFixed(3)}</div>
                </div>
                {selectedNode.pruned_reason && (
                  <div className="p-2 rounded bg-rose-500/10 border border-rose-500/30 text-rose-500 text-[11px]">
                    Blocked by RuleSeal: {selectedNode.pruned_reason}
                  </div>
                )}
                {selectedNode.explanation && (
                  <p className="text-[11px] text-slate-500 dark:text-slate-400">{selectedNode.explanation}</p>
                )}
              </div>
            ) : (
              <p className="text-xs text-slate-400">Click any node in the Digital Twin tree to inspect MCTS rollouts.</p>
            )}
          </div>

          <div className="rounded-xl border border-slate-200 dark:border-navy-800 bg-white dark:bg-navy-900 p-4">
            <h2 className="text-sm font-semibold mb-2">Profit vs. Acceptance Trade-Off</h2>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <ScatterChart margin={{ top: 10, right: 10, bottom: 10, left: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                  <XAxis
                    type="number"
                    dataKey="accept_prob"
                    name="Accept Prob"
                    domain={[0, 1]}
                    tickFormatter={(v) => `${Math.round(v * 100)}%`}
                    tick={{ fontSize: 10 }}
                  />
                  <YAxis type="number" dataKey="profit" name="Deal Profit ₹" tick={{ fontSize: 10 }} />
                  <ZAxis type="number" dataKey="utility_score" range={[60, 220]} />
                  <Tooltip
                    formatter={(val: any, name: any) =>
                      name === 'Accept Prob' ? `${(Number(val) * 100).toFixed(1)}%` : `₹${Number(val).toLocaleString()}`
                    }
                  />
                  <Scatter name="Candidates" data={snapshot.tradeoff_curve} fill="#14b8a6" />
                </ScatterChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
