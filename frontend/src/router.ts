import { useEffect, useState } from 'react'

import type { PageId } from './content'

export type Route = { page: PageId | 'landing'; params: URLSearchParams }

const PAGES: PageId[] = [
  'overview',
  'problem',
  'how',
  'graph',
  'telemetry',
  'what-if',
  'recommendation',
  'results',
  'requirements',
  'architecture',
  'methods',
  'roadmap',
]

function parse(hash: string): Route {
  const [path, query = ''] = hash.replace(/^#\/?/, '').split('?')
  const page = (PAGES as string[]).includes(path) ? (path as PageId) : 'landing'
  return { page, params: new URLSearchParams(query) }
}

export function useRoute(): Route {
  const [route, setRoute] = useState(() => parse(window.location.hash))
  useEffect(() => {
    const onChange = () => setRoute(parse(window.location.hash))
    window.addEventListener('hashchange', onChange)
    return () => window.removeEventListener('hashchange', onChange)
  }, [])
  return route
}

export function href(page: PageId | 'landing', params?: Record<string, string | number>): string {
  if (page === 'landing') return '#/'
  const q = params ? `?${new URLSearchParams(Object.entries(params).map(([k, v]) => [k, String(v)]))}` : ''
  return `#/${page}${q}`
}

export function navigate(page: PageId | 'landing', params?: Record<string, string | number>) {
  window.location.hash = href(page, params)
}
