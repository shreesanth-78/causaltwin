import { useCallback, useEffect, useRef, useState } from 'react'

import { api } from './api'
import type { EventKind, GraphView, Header, RelearnResult, Row } from './types'

const BUFFER = 720

export type Live = {
  header: Header | null
  rows: Row[]
  graph: GraphView | null
  playing: boolean
  speed: number
  busy: string | null
  error: string | null
  lastRelearn: RelearnResult | null
  start: (fast: boolean, backgroundRate: number) => Promise<void>
  step: (n: number) => Promise<void>
  play: () => void
  pause: () => void
  setSpeed: (steps: number) => void
  inject: (kind: EventKind, magnitude: number, duration: number) => Promise<void>
  regime: (shift: string | null) => Promise<void>
  relearn: (force: boolean) => Promise<void>
  clearError: () => void
}

export function useLive(): Live {
  const [header, setHeader] = useState<Header | null>(null)
  const [rows, setRows] = useState<Row[]>([])
  const [graph, setGraph] = useState<GraphView | null>(null)
  const [playing, setPlaying] = useState(false)
  const [speed, setSpeedState] = useState(5)
  const [busy, setBusy] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [lastRelearn, setLastRelearn] = useState<RelearnResult | null>(null)
  const source = useRef<EventSource | null>(null)

  const append = useCallback((next: Row[]) => {
    setRows((prev) => {
      const merged = prev.concat(next)
      return merged.length > BUFFER ? merged.slice(merged.length - BUFFER) : merged
    })
  }, [])

  const closeStream = useCallback(() => {
    source.current?.close()
    source.current = null
    setPlaying(false)
  }, [])

  const openStream = useCallback(
    (sid: string, steps: number) => {
      source.current?.close()
      const es = new EventSource(api.streamUrl(sid, steps, 300))
      es.addEventListener('tick', (msg) => {
        const data = JSON.parse((msg as MessageEvent<string>).data) as Header & { rows: Row[] }
        const { rows: newRows, ...head } = data
        setHeader(head)
        append(newRows)
      })
      es.addEventListener('end', () => closeStream())
      es.onerror = () => {
        closeStream()
        setError('Stream disconnected')
      }
      source.current = es
      setPlaying(true)
    },
    [append, closeStream],
  )

  useEffect(() => () => source.current?.close(), [])

  const run = useCallback(async (label: string, fn: () => Promise<void>) => {
    setBusy(label)
    setError(null)
    try {
      await fn()
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      setBusy(null)
    }
  }, [])

  const refresh = useCallback(async (sid: string) => {
    const s = await api.session(sid, 0)
    const { rows: _ignored, graph: g, ...head } = s
    void _ignored
    setHeader(head)
    setGraph(g)
  }, [])

  const start = useCallback(
    (fast: boolean, backgroundRate: number) =>
      run('Learning the causal twin…', async () => {
        closeStream()
        const s = await api.createSession(fast, backgroundRate)
        const { rows: r, graph: g, ...head } = s
        setHeader(head)
        setRows(r)
        setGraph(g)
        setLastRelearn(null)
      }),
    [run, closeStream],
  )

  const step = useCallback(
    (n: number) =>
      run(`Stepping ${n} min…`, async () => {
        if (!header) return
        const res = await api.step(header.id, n)
        const { rows: r, ...head } = res
        setHeader(head)
        append(r)
      }),
    [run, header, append],
  )

  const play = useCallback(() => {
    if (header) openStream(header.id, speed)
  }, [header, openStream, speed])

  // The server notices a closed stream only on its next tick, so it may have advanced a
  // few steps past the last row we received: re-sync rows and header after pausing.
  const pause = useCallback(() => {
    closeStream()
    if (!header) return
    const sid = header.id
    window.setTimeout(() => {
      api
        .session(sid, BUFFER)
        .then((s) => {
          const { rows: r, graph: g, ...head } = s
          setHeader(head)
          setRows(r)
          setGraph(g)
        })
        .catch(() => undefined)
    }, 800)
  }, [closeStream, header])

  const setSpeed = useCallback(
    (steps: number) => {
      setSpeedState(steps)
      if (playing && header) openStream(header.id, steps)
    },
    [playing, header, openStream],
  )

  const inject = useCallback(
    (kind: EventKind, magnitude: number, duration: number) =>
      run('Injecting…', async () => {
        if (!header) return
        setHeader(await api.inject(header.id, kind, magnitude, duration))
      }),
    [run, header],
  )

  const regime = useCallback(
    (shift: string | null) =>
      run('Switching regime…', async () => {
        if (!header) return
        setHeader(await api.regime(header.id, shift))
      }),
    [run, header],
  )

  const relearn = useCallback(
    (force: boolean) =>
      run('Scanning for drift / re-learning…', async () => {
        if (!header) return
        const wasPlaying = playing
        closeStream()
        const res = await api.relearn(header.id, force)
        setLastRelearn(res)
        setGraph(res.graph)
        await refresh(header.id)
        if (wasPlaying) openStream(header.id, speed)
      }),
    [run, header, playing, closeStream, refresh, openStream, speed],
  )

  return {
    header,
    rows,
    graph,
    playing,
    speed,
    busy,
    error,
    lastRelearn,
    start,
    step,
    play,
    pause,
    setSpeed,
    inject,
    regime,
    relearn,
    clearError: () => setError(null),
  }
}
