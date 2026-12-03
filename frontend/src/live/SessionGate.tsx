import { useState } from 'react'
import type { ReactNode } from 'react'

import { Icon } from '../components/icons'
import { Button, Card, Eyebrow } from '../components/ui'
import { HOSTED_API } from '../config'
import { errors as errorCopy, live as copy } from '../content'
import { useApiHealth } from '../hooks'
import { useLiveSession } from './context'

/** Renders ``children`` once a live session exists; otherwise a card to start one. */
export default function SessionGate({ children }: { children: ReactNode }) {
  const session = useLiveSession()
  // Poll faster while the start card is shown so warm-up progress appears promptly.
  const { status: health, models } = useApiHealth(5000)
  const [fast, setFast] = useState(false)
  const [background, setBackground] = useState(true)

  if (session.header) return <>{children}</>
  const model = models ? (fast ? models.fast : models.full) : null
  const busy = session.busy !== null
  return (
    <Card className="flex flex-col items-center px-6 py-14 text-center">
      <span className="grid h-12 w-12 place-items-center rounded-2xl bg-gradient-to-br from-indigo-500 to-sky-400 text-white shadow-md">
        <Icon name="server" className="h-6 w-6" />
      </span>
      <Eyebrow className="mt-5 text-indigo-500">{copy.gateEyebrow}</Eyebrow>
      <h2 className="mt-2 text-2xl font-semibold text-slate-900">{copy.gateTitle}</h2>
      <p className="mt-3 max-w-2xl text-sm leading-relaxed text-slate-600">{copy.gateText}</p>
      <p className="mt-2 text-xs text-slate-400">{copy.gateTiming}</p>
      {health === 'ok' && model && model.state !== 'idle' && (
        <p
          className={`mt-3 rounded-full border px-3 py-1 text-xs ${
            model.state === 'ready'
              ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
              : model.state === 'failed'
                ? 'border-rose-200 bg-rose-50 text-rose-700'
                : 'border-amber-200 bg-amber-50 text-amber-700'
          }`}
        >
          {model.state === 'ready'
            ? errorCopy.ready
            : model.state === 'failed'
              ? errorCopy.warmFailed(model.error ?? '')
              : errorCopy.warming('')}
        </p>
      )}
      <div className="mt-6 flex flex-wrap justify-center gap-5 text-sm text-slate-600">
        <label className="flex items-center gap-2">
          <input type="checkbox" checked={fast} onChange={(e) => setFast(e.target.checked)} className="accent-indigo-600" />
          {copy.fast}
        </label>
        <label className="flex items-center gap-2">
          <input type="checkbox" checked={background} onChange={(e) => setBackground(e.target.checked)} className="accent-indigo-600" />
          {copy.background}
        </label>
      </div>
      <Button className="mt-6" icon="play" disabled={busy || health === 'down'} onClick={() => void session.start(fast, background ? 4 : 0)}>
        {busy ? copy.starting : copy.start}
      </Button>
      {busy && <div className="mt-4 h-1 w-64 overflow-hidden rounded-full bg-slate-100"><div className="h-1 w-1/3 animate-pulse rounded-full bg-indigo-500" /></div>}
      {health === 'down' && (
        <p className={`mt-4 text-sm ${HOSTED_API ? 'text-amber-700' : 'text-rose-600'}`}>{HOSTED_API ? copy.apiWaking : copy.apiDown}</p>
      )}
      {session.error && <p className="mt-4 text-sm text-rose-600">{session.error}</p>}
    </Card>
  )
}
