import { useState } from 'react'

import { EVENT_COLORS, LABELS, clock } from '../format'
import type { EventKind, Header, Regime, RelearnResult } from '../types'

type Props = {
  header: Header
  regimes: Regime[]
  busy: boolean
  lastRelearn: RelearnResult | null
  onInject: (kind: EventKind, magnitude: number, duration: number) => void
  onRegime: (shift: string | null) => void
  onRelearn: (force: boolean) => void
}

const KINDS: { kind: EventKind; label: string; duration: number }[] = [
  { kind: 'deploy', label: 'Bad deploy', duration: 120 },
  { kind: 'config_push', label: 'Config push', duration: 60 },
  { kind: 'traffic_spike', label: 'Traffic spike', duration: 45 },
]

export default function SimControls({ header, regimes, busy, lastRelearn, onInject, onRegime, onRelearn }: Props) {
  const [magnitude, setMagnitude] = useState(1)
  const [force, setForce] = useState(false)
  const shift = regimes[0]

  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
      <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-400">Simulation &amp; drift</h2>

      <div className="mb-1 flex items-center justify-between text-xs text-slate-400">
        <span>Inject incident (from now)</span>
        <span>magnitude {magnitude.toFixed(2)}</span>
      </div>
      <input
        type="range"
        min={0.2}
        max={1}
        step={0.05}
        value={magnitude}
        onChange={(e) => setMagnitude(Number(e.target.value))}
        className="mb-2 w-full accent-indigo-400"
        aria-label="Incident magnitude"
      />
      <div className="grid grid-cols-3 gap-2">
        {KINDS.map((k) => (
          <button
            key={k.kind}
            disabled={busy}
            onClick={() => onInject(k.kind, magnitude, k.duration)}
            className="rounded-lg border px-2 py-2 text-xs font-medium transition hover:brightness-125 disabled:opacity-40"
            style={{ borderColor: EVENT_COLORS[k.kind], color: EVENT_COLORS[k.kind] }}
          >
            {k.label}
            <span className="block text-[10px] text-slate-400">{k.duration} min</span>
          </button>
        ))}
      </div>

      {header.active_events.length > 0 && (
        <ul className="mt-2 space-y-0.5 text-xs text-slate-400">
          {header.active_events.map((e) => (
            <li key={`${e.kind}-${e.start}`}>
              <span style={{ color: EVENT_COLORS[e.kind] }}>●</span> {LABELS[e.kind]} active until {clock(e.end)}
              <span className="text-slate-500"> (magnitude {e.magnitude})</span>
            </li>
          ))}
        </ul>
      )}

      <div className="mt-4 border-t border-slate-800 pt-3">
        <div className="mb-2 text-xs text-slate-400">
          Regime: <span className="font-medium text-slate-200">{header.regime ?? 'base'}</span>
        </div>
        {shift && (
          <p className="mb-2 text-[11px] leading-snug text-slate-500">
            <span className="text-fuchsia-300">{shift.name}</span> adds{' '}
            {shift.adds.map((e) => `${e[0]} → ${e[1]}`).join(', ')}; removes{' '}
            {shift.removes.map((e) => `${e[0]} → ${e[1]}`).join(', ')}.
          </p>
        )}
        <div className="grid grid-cols-2 gap-2">
          <button
            disabled={busy || !shift || header.regime === shift?.name}
            onClick={() => shift && onRegime(shift.name)}
            className="rounded-lg border border-fuchsia-500/60 px-2 py-2 text-xs font-medium text-fuchsia-300 hover:bg-fuchsia-500/10 disabled:opacity-40"
          >
            Trigger regime shift
          </button>
          <button
            disabled={busy || header.regime === null}
            onClick={() => onRegime(null)}
            className="rounded-lg border border-slate-600 px-2 py-2 text-xs font-medium text-slate-300 hover:bg-slate-700/40 disabled:opacity-40"
          >
            Revert to base
          </button>
        </div>
      </div>

      <div className="mt-4 border-t border-slate-800 pt-3">
        <div className="flex items-center gap-2">
          <button
            disabled={busy}
            onClick={() => onRelearn(force)}
            className="flex-1 rounded-lg bg-indigo-500 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-400 disabled:opacity-40"
          >
            Scan for drift &amp; re-learn
          </button>
          <label className="flex items-center gap-1 text-xs text-slate-400">
            <input type="checkbox" checked={force} onChange={(e) => setForce(e.target.checked)} className="accent-indigo-400" />
            force
          </label>
        </div>
        {lastRelearn && (
          <div className="mt-2 space-y-1 text-xs text-slate-300">
            <div>
              Status: <span className="font-semibold">{lastRelearn.status.replace('_', ' ')}</span>
              {lastRelearn.change_point !== null && (
                <span className="text-slate-400"> · change at {clock(lastRelearn.change_point)}</span>
              )}
            </div>
            {lastRelearn.changed_nodes.length > 0 && (
              <div className="text-fuchsia-300">changed mechanism: {lastRelearn.changed_nodes.join(', ')}</div>
            )}
            {lastRelearn.edges_added.length > 0 && (
              <div className="text-emerald-400">+ {lastRelearn.edges_added.map((e) => `${e[0]}→${e[1]}`).join(', ')}</div>
            )}
            {lastRelearn.edges_removed.length > 0 && (
              <div className="text-rose-400">− {lastRelearn.edges_removed.map((e) => `${e[0]}→${e[1]}`).join(', ')}</div>
            )}
            {lastRelearn.edges_retained.length > 0 && (
              <div className="text-slate-500">
                {lastRelearn.edges_retained.length} edges retained: {lastRelearn.unobserved.join(', ')} never varied in the
                re-learning data
              </div>
            )}
            {lastRelearn.status === 'insufficient_data' && (
              <div className="text-slate-500">Needs ≥ 2160 minutes since the last re-learn.</div>
            )}
            {lastRelearn.status === 'drift_detected' && (
              <div className="text-slate-500">Drift found; waiting for 1440 post-change minutes to re-learn.</div>
            )}
          </div>
        )}
      </div>
    </section>
  )
}
