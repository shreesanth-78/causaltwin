import { insights as copy } from '../content'
import { TONE_CLASS } from '../insights'
import type { Tone } from '../insights'
import type { RefutationTest } from '../types'
import { Icon } from './icons'
import { Button, Eyebrow } from './ui'

export type InspectorData = {
  title: string
  lag: string
  confidence: string
  inTruth?: boolean
  refutation: { label: string; detail: string; tone: Tone }
  tests?: RefutationTest[]
  estimate?: number | null
  onPath?: boolean | null
  why?: string
}

/** Panel over the graph canvas with the selected edge's evidence. */
export default function EdgeInspector({
  data,
  onClose,
  onRun,
  running = false,
  error,
}: {
  data: InspectorData
  onClose: () => void
  onRun?: () => void
  running?: boolean
  error?: string | null
}) {
  return (
    <aside
      aria-label={copy.inspector.eyebrow}
      className="absolute right-14 top-3 z-10 max-h-[calc(100%-1.5rem)] w-80 overflow-y-auto rounded-xl border border-slate-200 bg-white/95 p-4 text-xs shadow-lg backdrop-blur transition-all duration-200 ease-out"
    >
      <div className="flex items-start justify-between gap-2">
        <div>
          <Eyebrow>{copy.inspector.eyebrow}</Eyebrow>
          <div className="mt-1 text-sm font-semibold text-slate-900">{data.title}</div>
        </div>
        <button type="button" onClick={onClose} aria-label={copy.inspector.close} className="rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700">
          <Icon name="x" className="h-4 w-4" />
        </button>
      </div>
      <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1.5 text-slate-600">
        <dt className="text-slate-400">{copy.inspector.lag}</dt>
        <dd className="tabular-nums">{data.lag}</dd>
        <dt className="text-slate-400">{copy.inspector.stability}</dt>
        <dd className="tabular-nums">{data.confidence}</dd>
        {data.inTruth !== undefined && (
          <>
            <dt className="text-slate-400">{copy.inspector.truth}</dt>
            <dd className={data.inTruth ? 'text-emerald-700' : 'text-rose-600'}>{data.inTruth ? copy.inspector.inTruth : copy.inspector.notInTruth}</dd>
          </>
        )}
      </dl>

      <div className="mt-3 border-t border-slate-100 pt-3">
        <div className="flex items-center justify-between">
          <span className="font-medium text-slate-700">{copy.inspector.refutation}</span>
          <span className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold ${TONE_CLASS[data.refutation.tone]}`}>{data.refutation.label}</span>
        </div>
        <p className="mt-1 text-slate-500">{data.refutation.detail}</p>
        {data.estimate !== undefined && data.estimate !== null && (
          <p className="mt-1 tabular-nums text-slate-500">{copy.inspector.estimate(data.estimate.toFixed(3))}</p>
        )}
        {data.tests && data.tests.length > 0 && (
          <ul className="mt-2 space-y-1">
            {data.tests.map((t) => (
              <li key={t.name} className="flex items-center justify-between gap-2">
                <span>{copy.refutation.tests[t.name] ?? t.name}</span>
                <span className={t.passed ? 'text-emerald-600' : t.passed === false ? 'text-rose-600' : 'text-slate-400'}>
                  {t.passed ? '✓' : t.passed === false ? '✗' : '–'}
                  {t.p_value !== null && <span className="ml-1 tabular-nums text-slate-400">p={t.p_value.toFixed(2)}</span>}
                </span>
              </li>
            ))}
          </ul>
        )}
        {onRun && (
          <Button variant="secondary" icon="shield" className="mt-3 w-full" disabled={running} onClick={onRun}>
            {running ? copy.refutation.running : copy.refutation.run}
          </Button>
        )}
        {error && <p className="mt-2 text-rose-600">{error}</p>}
      </div>

      {data.onPath !== undefined && data.onPath !== null && (
        <div className="mt-3 border-t border-slate-100 pt-3">
          <div className={`font-medium ${data.onPath ? 'text-indigo-700' : 'text-slate-500'}`}>{data.onPath ? copy.inspector.onPath : copy.inspector.offPath}</div>
          {data.why && (
            <p className="mt-1 leading-relaxed text-slate-600">
              <span className="text-slate-400">{copy.inspector.narrative}: </span>
              {data.why}
            </p>
          )}
        </div>
      )}
    </aside>
  )
}
