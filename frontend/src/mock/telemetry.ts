/** Deterministic mock telemetry stream (simulated demo data), all series on a 0-100 scale. */

export type TelemetryPoint = {
  t: number
  latency: number
  cpu: number
  traffic: number
  risk: number
}

export type TelemetryEvent = { t: number; kind: 'deploy' | 'spike' }

function mulberry32(seed: number) {
  let a = seed >>> 0
  return () => {
    a = (a + 0x6d2b79f5) >>> 0
    let x = Math.imul(a ^ (a >>> 15), 1 | a)
    x = (x + Math.imul(x ^ (x >>> 7), 61 | x)) ^ x
    return ((x ^ (x >>> 14)) >>> 0) / 4294967296
  }
}

const clamp = (v: number) => Math.max(0, Math.min(100, v))

/** Stateful generator: call ``next()`` for each new point. */
export function createTelemetryStream(seed = 7) {
  const rand = mulberry32(seed)
  const noise = (scale: number) => (rand() + rand() + rand() - 1.5) * scale
  let t = 0
  let nextEvent = 40
  let kindToggle = 0
  let deployLeft = 0
  let spikeLeft = 0
  const events: TelemetryEvent[] = []

  function next(): TelemetryPoint {
    if (t === nextEvent) {
      const kind = kindToggle++ % 2 === 0 ? 'deploy' : 'spike'
      events.push({ t, kind })
      if (kind === 'deploy') deployLeft = 26
      else spikeLeft = 18
      nextEvent = t + 70 + Math.floor(rand() * 40)
    }
    const deploy = deployLeft > 0 ? Math.sin((Math.PI * (26 - deployLeft)) / 26) : 0
    const spike = spikeLeft > 0 ? Math.sin((Math.PI * (18 - spikeLeft)) / 18) : 0
    deployLeft = Math.max(0, deployLeft - 1)
    spikeLeft = Math.max(0, spikeLeft - 1)

    const traffic = clamp(42 + 8 * Math.sin(t / 38) + 32 * spike + noise(3))
    const cpu = clamp(0.75 * traffic + 12 + noise(3))
    const latency = clamp(26 + 0.3 * traffic + 52 * deploy + 22 * spike + noise(3))
    const risk = clamp(8 + Math.max(0, latency - 40) * 1.55 + noise(2))
    const point = { t, latency, cpu, traffic, risk }
    t += 1
    return point
  }

  return { next, events }
}
