import { live as copy } from '../content'
import { clock } from '../format'
import { useLiveSession } from './context'

/** Header chip with the live session's clock, regime and graph version. */
export default function LiveChip() {
  const { header, busy, error, clearError } = useLiveSession()
  return (
    <div className="flex items-center gap-2 text-xs">
      {header && (
        <span className="rounded-md border border-emerald-200 bg-emerald-50 px-2 py-1 font-mono tabular-nums text-emerald-800">
          {copy.chip(clock(header.time), header.regime ?? copy.baseRegime, header.graph_version)}
        </span>
      )}
      {busy && <span className="animate-pulse text-indigo-600">{busy}</span>}
      {error && (
        <button type="button" onClick={clearError} className="text-rose-600 hover:underline" title={copy.dismiss}>
          {error}
        </button>
      )}
    </div>
  )
}
