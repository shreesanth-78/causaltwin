import { useEffect, useState } from 'react'

type Health = {
  status: string
  service: string
  version: string
  narration_mode: string
}

type State =
  | { kind: 'loading' }
  | { kind: 'ok'; health: Health }
  | { kind: 'error'; message: string }

export default function App() {
  const [state, setState] = useState<State>({ kind: 'loading' })

  useEffect(() => {
    const controller = new AbortController()
    fetch('/api/health', { signal: controller.signal })
      .then(async (res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        setState({ kind: 'ok', health: (await res.json()) as Health })
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return
        setState({ kind: 'error', message: err instanceof Error ? err.message : String(err) })
      })
    return () => controller.abort()
  }, [])

  return (
    <main className="min-h-screen bg-slate-950 text-slate-100 flex items-center justify-center p-6">
      <div className="w-full max-w-md rounded-2xl border border-slate-800 bg-slate-900 p-8 shadow-xl">
        <h1 className="text-2xl font-semibold tracking-tight">CausalTwin</h1>
        <p className="mt-1 text-sm text-slate-400">
          Causal digital twin for root-cause analysis and what-if simulation
        </p>

        <div className="mt-6 flex items-center gap-3" data-testid="api-status">
          <span
            className={
              'inline-block h-3 w-3 rounded-full ' +
              (state.kind === 'ok'
                ? 'bg-emerald-400'
                : state.kind === 'error'
                  ? 'bg-rose-500'
                  : 'bg-amber-400 animate-pulse')
            }
          />
          <span className="font-medium">
            {state.kind === 'loading' && 'Checking API…'}
            {state.kind === 'ok' && `API ${state.health.status}`}
            {state.kind === 'error' && `API unreachable (${state.message})`}
          </span>
        </div>

        {state.kind === 'ok' && (
          <dl className="mt-4 grid grid-cols-2 gap-y-1 text-sm text-slate-300">
            <dt className="text-slate-500">Service</dt>
            <dd>{state.health.service}</dd>
            <dt className="text-slate-500">Version</dt>
            <dd>{state.health.version}</dd>
            <dt className="text-slate-500">Narration</dt>
            <dd>{state.health.narration_mode}</dd>
          </dl>
        )}
      </div>
    </main>
  )
}
