# Deployment

The public deployment has two parts, both free tiers:

| Part | Host | What it serves | Updates |
|---|---|---|---|
| Dashboard | Vercel | the React app (static build of `frontend/`) | every push to `main` (Vercel's Git integration) |
| API | Render (free web service, Docker) | the FastAPI service from `backend/Dockerfile`, with the evaluation reports and a prebuilt model | every push to `main` (`render.yaml` Blueprint, auto-deploy) |

The dashboard calls the API directly over HTTPS (`VITE_API_BASE`), and the API allows
cross-origin requests, so live streaming goes straight to the API.

Vercel cannot run the API itself, for two reasons:

- **Size:** the scientific Python stack (LightGBM, XGBoost, SHAP, tigramite, DoWhy) is about
  2 GB, far beyond Vercel's function size limit.
- **State:** live sessions keep state in memory and stream for minutes. Vercel functions are
  stateless and time-limited.

The API fits Render's free instance: it uses about 180 MB at idle and about 320 MB at its
peak (measured), within the 512 MB limit.

## One-time setup

### 1. Render (API)

1. Sign up at https://render.com **with GitHub**.
2. **New + → Blueprint →** connect the `causaltwin` repository. Render reads `render.yaml` (a
   free Docker web service named `causaltwin-api`, with its environment set) and builds it.
   The first build takes about 10–15 minutes.
3. When it is live, note the URL: `https://causaltwin-api.onrender.com`, or similar. Check
   `<url>/api/health`.

### 2. Vercel (dashboard)

1. Sign up at https://vercel.com **with GitHub**.
2. **Add New → Project →** import `causaltwin`.
3. **Root Directory:** `frontend`. The framework (Vite) and build settings come from
   `frontend/vercel.json`.
4. **Environment Variables:** `VITE_API_BASE` = the Render URL from step 1.3, with no
   trailing slash. Leave `VITE_USE_MOCK` unset so the dashboard uses the live API.
5. **Deploy.** The app is served at `https://<project>.vercel.app`.

## Behaviour to expect on the free tiers

- **Sleep:** Render's free service sleeps after 15 minutes without requests. The next visit
  wakes it in about a minute. Meanwhile the dashboard shows "Server waking up…" and
  reconnects by itself. The landing and Overview pages show labelled design placeholders
  until the API answers, then switch to the evaluated results.
- **CPU:** the free instance has 0.1 CPU, so heavy actions are slow. Measured on a local
  0.1-CPU, 512 MB replica:
  ready about 100 s after start (the prebuilt model loads from disk), new session 5 s,
  correlation court about 110 s, what-if with ground truth about 25 s, what-if with an
  interval about 145 s, narrative under 1 s; memory peaked at 240 MB of 512 MB. The hosted
  dashboard asks for fewer simulation runs and waits up to 10 minutes for these calls.
- **Model cache:** the image contains the learned full model and its interval ensemble
  (`PREBUILD_MODEL=full`), so a woken service does not relearn.
- **Restarts:** a restart clears in-memory sessions. The dashboard notices and returns to
  the start card.
- **Shared server:** sessions are per browser, but they all share the one small instance.

## Local equivalents

- `docker compose up --build`: the same two services on http://localhost:8080.
- `make api` + `make web`: the native development setup.
