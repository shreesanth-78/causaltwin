/** Build-time switches and project placeholders. Copy lives in content.ts. */

/** True when the dashboard runs on the mock data layer (set VITE_USE_MOCK=true). */
export const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true'

/** Backend health endpoint (proxied to FastAPI by Vite in development). */
export const HEALTH_URL = '/api/health'
export const HEALTH_POLL_MS = 15000

/** Project links and credits: placeholders until filled in. */
export const PROJECT = {
  builder: '[Builder name]',
  githubUrl: '',
  videoUrl: '',
}
