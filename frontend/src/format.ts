export function clock(minute: number): string {
  const day = Math.floor(minute / 1440) + 1
  const m = minute % 1440
  const hh = String(Math.floor(m / 60)).padStart(2, '0')
  const mm = String(m % 60).padStart(2, '0')
  return `Day ${day} ${hh}:${mm}`
}

export function pct(p: number | undefined | null, digits = 1): string {
  if (p === undefined || p === null || Number.isNaN(p)) return '–'
  return `${(p * 100).toFixed(digits)}%`
}

export function num(x: number | undefined | null, digits = 2): string {
  if (x === undefined || x === null || Number.isNaN(x)) return '–'
  return x.toFixed(digits)
}

export const LABELS: Record<string, string> = {
  traffic_spike: 'traffic spike',
  deploy: 'deploy',
  config_push: 'config push',
  traffic_rps: 'traffic (req/s)',
  cpu_util: 'CPU %',
  memory_util: 'memory %',
  gc_pause_ms: 'GC pause ms',
  cache_hit_rate: 'cache hit rate',
  db_connections: 'DB pool %',
  db_latency_ms: 'DB latency ms',
  api_latency_ms: 'API latency ms',
  error_rate: 'error rate',
  outage: 'outage',
}

export const EVENT_COLORS: Record<string, string> = {
  deploy: '#a78bfa',
  config_push: '#38bdf8',
  traffic_spike: '#fbbf24',
}

export const VERDICT_STYLE: Record<string, string> = {
  prevented: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
  mitigated: 'bg-sky-500/15 text-sky-300 border-sky-500/40',
  ineffective: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
  trap: 'bg-rose-500/15 text-rose-300 border-rose-500/40',
  no_incident: 'bg-slate-500/15 text-slate-300 border-slate-500/40',
}
