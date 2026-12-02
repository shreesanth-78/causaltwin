import { useEffect, useState } from 'react'

import { api } from './api'
import CausalGraph from './components/CausalGraph'
import Recommend from './components/Recommend'
import SimControls from './components/SimControls'
import Telemetry from './components/Telemetry'
import WhatIf from './components/WhatIf'
import { clock, pct } from './format'
import type { Lever, Regime } from './types'
import { useLive } from './useLive'

const SPEEDS = [
  { steps: 1, label: '1×' },
  { steps: 5, label: '5×' },
  { steps: 15, label: '15×' },
  { steps: 60, label: '60×' },
]

export default function App() {
  const live = useLive()
  const [levers, setLevers] = useState<Lever[]>([])
  const [regimes, setRegimes] = useState<Regime[]>([])
  const [fast, setFast] = useState(false)
  const [background, setBackground] = useState(true)
  const [health, setHealth] = useState<'checking' | 'ok' | 'down'>('checking')

  const h = live.header
  const sessionId = h?.id

  // Load (or, if the API was not up yet, re-load) health and catalogs; retried whenever a
  // new session starts so a backend restart never leaves the panels without levers.
  useEffect(() => {
    let cancelled = false
    fetch('/api/health')
      .then((r) => !cancelled && setHealth(r.ok ? 'ok' : 'down'))
      .catch(() => !cancelled && setHealth('down'))
    api
      .levers()
      .then((l) => !cancelled && setLevers(l))
      .catch(() => undefined)
    api
      .regimes()
      .then((r) => !cancelled && setRegimes(r))
      .catch(() => undefined)
    return () => {
      cancelled = true
    }
  }, [sessionId])
  const recent = live.rows.slice(-60)
  const recentOutage = recent.length ? recent.reduce((n, r) => n + r.outage, 0) / recent.length : 0
  const busy = live.busy !== null

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="sticky top-0 z-10 border-b border-slate-800 bg-slate-950/90 px-6 py-3 backdrop-blur">
        <div className="flex flex-wrap items-center gap-4">
          <div>
            <h1 className="text-lg font-semibold tracking-tight">CausalTwin</h1>
            <p className="text-[11px] text-slate-500">causal digital twin · why systems fail and the smallest fix</p>
          </div>

          {h ? (
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="rounded-md bg-slate-800 px-2 py-1 font-mono">{clock(h.time)}</span>
              <span className={`rounded-md px-2 py-1 ${h.regime ? 'bg-fuchsia-500/20 text-fuchsia-300' : 'bg-slate-800 text-slate-300'}`}>
                regime: {h.regime ?? 'base'}
              </span>
              <span
                className={`rounded-md px-2 py-1 ${recentOutage > 0 ? 'bg-rose-500/20 text-rose-300' : 'bg-emerald-500/15 text-emerald-300'}`}
              >
                outage (last hour): {pct(recentOutage, 0)}
              </span>
              {h.drift && (
                <span className="rounded-md bg-indigo-500/20 px-2 py-1 text-indigo-300">
                  drift: {h.drift.status.replace('_', ' ')}
                </span>
              )}
              <span className="rounded-md bg-slate-800 px-2 py-1 text-slate-400">graph v{h.graph_version}</span>
            </div>
          ) : (
            <span className={`text-xs ${health === 'down' ? 'text-rose-400' : 'text-slate-500'}`}>
              API {health === 'checking' ? 'checking…' : health === 'ok' ? 'ok' : 'unreachable'}
            </span>
          )}

          <div className="ml-auto flex flex-wrap items-center gap-2 text-xs">
            {h && (
              <>
                <button
                  onClick={live.playing ? live.pause : live.play}
                  disabled={busy}
                  className={`rounded-lg px-3 py-1.5 font-semibold ${live.playing ? 'bg-amber-500 text-slate-950' : 'bg-sky-500 text-white'} disabled:opacity-40`}
                >
                  {live.playing ? 'Pause' : 'Play'}
                </button>
                <div className="flex overflow-hidden rounded-lg border border-slate-700">
                  {SPEEDS.map((s) => (
                    <button
                      key={s.steps}
                      onClick={() => live.setSpeed(s.steps)}
                      className={`px-2 py-1.5 ${live.speed === s.steps ? 'bg-slate-700 text-white' : 'text-slate-400 hover:bg-slate-800'}`}
                      title={`${s.steps} simulated min per tick`}
                    >
                      {s.label}
                    </button>
                  ))}
                </div>
                <button onClick={() => live.step(10)} disabled={busy || live.playing} className="rounded-lg border border-slate-700 px-2 py-1.5 hover:bg-slate-800 disabled:opacity-40">
                  +10 min
                </button>
                <button onClick={() => live.step(60)} disabled={busy || live.playing} className="rounded-lg border border-slate-700 px-2 py-1.5 hover:bg-slate-800 disabled:opacity-40">
                  +60 min
                </button>
              </>
            )}
            <label className="flex items-center gap-1 text-slate-400" title="Random incidents (about 4 per simulated day) so the stream keeps producing evidence">
              <input type="checkbox" checked={background} onChange={(e) => setBackground(e.target.checked)} className="accent-sky-400" />
              background incidents
            </label>
            <label className="flex items-center gap-1 text-slate-400" title="Smaller training setup: faster start">
              <input type="checkbox" checked={fast} onChange={(e) => setFast(e.target.checked)} className="accent-sky-400" />
              fast
            </label>
            <button
              onClick={() => live.start(fast, background ? 4 : 0)}
              disabled={busy}
              className="rounded-lg bg-indigo-500 px-3 py-1.5 font-semibold text-white hover:bg-indigo-400 disabled:opacity-40"
            >
              {h ? 'New session' : 'Start session'}
            </button>
          </div>
        </div>
        {(live.busy || live.error) && (
          <div className="mt-2 text-xs">
            {live.busy && <span className="animate-pulse text-sky-300">{live.busy}</span>}
            {live.error && (
              <span className="text-rose-400">
                {live.error}{' '}
                <button className="underline" onClick={live.clearError}>
                  dismiss
                </button>
              </span>
            )}
          </div>
        )}
      </header>

      {!h ? (
        <main className="mx-auto max-w-2xl px-6 py-20 text-center">
          <h2 className="text-2xl font-semibold">Start a live twin</h2>
          <p className="mt-3 text-sm text-slate-400">
            A session learns the causal graph and structural model from history (≈ 1 min the first time, cached
            afterwards; “fast” is quicker), then runs a simulated microservices cluster you can stream, break and fix.
          </p>
          <button
            onClick={() => live.start(fast, background ? 4 : 0)}
            disabled={busy}
            className="mt-6 rounded-lg bg-indigo-500 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-400 disabled:opacity-40"
          >
            {busy ? live.busy : 'Start session'}
          </button>
        </main>
      ) : (
        <main className="grid gap-4 p-4 xl:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
          <Telemetry rows={live.rows} events={h.events} regimes={h.regimes} />
          <CausalGraph graph={live.graph} changed={live.lastRelearn?.changed_nodes ?? []} />
          <div className="grid gap-4 md:grid-cols-2 xl:col-span-2 xl:grid-cols-[1fr_1fr_2fr]">
            <SimControls
              header={h}
              regimes={regimes}
              busy={busy}
              lastRelearn={live.lastRelearn}
              onInject={live.inject}
              onRegime={live.regime}
              onRelearn={live.relearn}
            />
            <WhatIf sid={h.id} levers={levers} disabled={busy} />
            <div className="md:col-span-2 xl:col-span-1">
              <Recommend sid={h.id} disabled={busy} />
            </div>
          </div>
        </main>
      )}
    </div>
  )
}
