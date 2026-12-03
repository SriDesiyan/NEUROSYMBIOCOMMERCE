import React from 'react'

export const BrandMark: React.FC<{ className?: string }> = ({ className = 'w-9 h-9' }) => (
  <svg viewBox="0 0 48 48" fill="none" className={className} aria-label="NeuroSymbioCommerce emblem">
    <rect x="2" y="2" width="44" height="44" rx="11" className="fill-navy-900 dark:fill-navy-800 stroke-tealx-500/40" strokeWidth="1.5" />
    {/* Twin symmetric decision tree arcs */}
    <path d="M13 33C13 24 19 20 24 14C29 20 35 24 35 33" stroke="#14b8a6" strokeWidth="2.4" strokeLinecap="round" />
    <path d="M24 14V35" stroke="#22d3ee" strokeWidth="2.2" strokeLinecap="round" strokeDasharray="2.5 2.5" />
    {/* Shield node & twin vertices */}
    <circle cx="24" cy="14" r="3.6" fill="#22d3ee" />
    <circle cx="13" cy="33" r="3" fill="#14b8a6" />
    <circle cx="35" cy="33" r="3" fill="#14b8a6" />
    <circle cx="24" cy="35" r="3" fill="#f8fafc" stroke="#14b8a6" strokeWidth="1.6" />
  </svg>
)

export const TwinEmptyIllustration: React.FC = () => (
  <svg viewBox="0 0 260 130" fill="none" className="w-64 h-32 mx-auto opacity-85">
    <rect x="12" y="16" width="236" height="98" rx="14" className="stroke-slate-300 dark:stroke-navy-700" strokeDasharray="4 4" strokeWidth="1.5" />
    <circle cx="60" cy="65" r="14" className="fill-tealx-500/15 stroke-tealx-500" strokeWidth="1.8" />
    <circle cx="130" cy="40" r="12" className="fill-cyanx-500/15 stroke-cyanx-400" strokeWidth="1.8" />
    <circle cx="130" cy="90" r="12" className="fill-slate-400/15 stroke-slate-400" strokeWidth="1.5" />
    <circle cx="200" cy="40" r="12" className="fill-emerald-500/20 stroke-emerald-500" strokeWidth="1.8" />
    <circle cx="200" cy="90" r="12" className="fill-rose-500/15 stroke-rose-400" strokeWidth="1.5" />
    <path d="M74 61L118 42M74 69L118 88M142 40H188M142 90H188" className="stroke-slate-400 dark:stroke-slate-500" strokeWidth="1.5" />
  </svg>
)
