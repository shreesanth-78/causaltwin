/** Headline figures for the landing and overview pages: evaluated when the API is reachable,
 * design placeholders (clearly labelled) otherwise. */

import { useEffect, useState } from 'react'

import { api } from './api'
import { court as mockCourt, scoreboard as mockScore } from './mock'
import type { Scoreboard } from './types'

export type Headline = {
  source: 'evaluated' | 'placeholder'
  totalIncidents: number
  evaluatedIncidents: number
  noIncident: number | null
  causalPrevention: number
  naivePrevention: number
  naiveTrap: number | null
  graphF1: number
}

export const PLACEHOLDER: Headline = {
  source: 'placeholder',
  totalIncidents: mockCourt.incidents,
  evaluatedIncidents: mockCourt.incidents,
  noIncident: null,
  causalPrevention: mockCourt.causal.successRate,
  naivePrevention: mockCourt.naive.successRate,
  naiveTrap: null,
  graphF1: mockScore.graphF1,
}

type CourtDetail = {
  total_incidents: number
  evaluated_incidents: number
  no_incident_count: number
  causal: { prevention_rate: number }
  naive: { prevention_rate: number; trap_rate: number }
}

/** Evaluated headline from a scoreboard response, or the placeholders if anything is missing. */
export function headlineFrom(board: Scoreboard | null): Headline {
  const court = board?.benchmark.court as CourtDetail | null | undefined
  const f1 = board?.benchmark.metrics.find((m) => m.id === 'graph_f1')
  if (!court || !f1) return PLACEHOLDER
  return {
    source: 'evaluated',
    totalIncidents: court.total_incidents,
    evaluatedIncidents: court.evaluated_incidents,
    noIncident: court.no_incident_count,
    causalPrevention: court.causal.prevention_rate,
    naivePrevention: court.naive.prevention_rate,
    naiveTrap: court.naive.trap_rate,
    graphF1: f1.value,
  }
}

let pending: Promise<Headline> | null = null

/** Fetched once per page load and shared by every page that shows the headline. */
export function useHeadline(): Headline {
  const [headline, setHeadline] = useState<Headline>(PLACEHOLDER)
  useEffect(() => {
    let cancelled = false
    pending ??= api.scoreboard().then(headlineFrom, () => {
      pending = null // let a later page retry once the API is up
      return PLACEHOLDER
    })
    void pending.then((h) => !cancelled && setHeadline(h))
    return () => {
      cancelled = true
    }
  }, [])
  return headline
}
