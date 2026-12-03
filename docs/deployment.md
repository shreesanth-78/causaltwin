# Deployment

The public deployment has two parts:

| Part | Host | What it serves | Updates |
|---|---|---|---|
| Dashboard | Vercel | the React app (static build of `frontend/`) | every push to `main` (Vercel's Git integration) |
| API | Hugging Face Space (Docker) | the FastAPI service from `backend/Dockerfile`, with the evaluation reports and a prebuilt model | every push to `main` that touches the backend (`.github/workflows/deploy-api.yml`) |

The dashboard calls the API directly over HTTPS (`VITE_API_BASE`), and the API allows
cross-origin requests. Live streaming therefore goes straight to the API and is not limited
by Vercel's function timeouts.

Vercel cannot run the API itself, for two reasons:

- **Size:** the scientific Python stack (LightGBM, XGBoost, SHAP, tigramite, DoWhy) is about
  2 GB, far beyond Vercel's function size limit.
- **State:** live sessions keep state in memory and stream for minutes. Vercel functions are
  stateless and time-limited.

## One-time setup

### 1. Hugging Face Space (API)

1. Sign in at https://huggingface.co (a free account is enough).
2. **New Space:**
   - name: `causaltwin`;
   - SDK: **Docker**, with the *Blank* template;
   - hardware: **CPU basic (free)**;
   - visibility: **Public**.
3. **Settings → Access Tokens → Create new token.** Choose type *Write*, or a fine-grained
   token with write access to that Space, and copy it.

### 2. GitHub repository (connects the two)

1. **Settings → Secrets and variables → Actions → New repository secret:** `HF_TOKEN` = the
   token from step 1.3.
2. **Variables → New repository variable:** `HF_SPACE` = `<hf-user>/causaltwin`.
3. **Actions → Deploy API → Run workflow.** The Space builds in about 10–15 minutes the first
   time, then serves at `https://<hf-user>-causaltwin.hf.space` (check
   `https://<hf-user>-causaltwin.hf.space/api/health`).

### 3. Vercel (dashboard)

1. Sign in at https://vercel.com with GitHub.
2. **Add New → Project →** import `causaltwin`.
3. **Root Directory:** `frontend`. The framework (Vite) and build settings come from
   `frontend/vercel.json`.
4. **Environment Variables:** `VITE_API_BASE` = `https://<hf-user>-causaltwin.hf.space` (no
   trailing slash). Leave `VITE_USE_MOCK` unset so the dashboard uses the live API.
5. **Deploy.** The app is served at `https://<project>.vercel.app`.

## Behaviour to expect

- **Sleeping Space:** a free Space sleeps after a period without visitors. The first visit
  then wakes it, which takes about one to two minutes. Meanwhile the dashboard shows
  "Server waking up…" and reconnects by itself. The landing and Overview pages show
  labelled design placeholders until the API answers, then switch to the evaluated results.
- **Model cache:** the image contains the learned full model (`PREBUILD_MODEL=full`), so a
  session starts within seconds once the Space is awake.
- **Restarts:** a restart clears in-memory sessions. The dashboard notices and returns to
  the start card.
- **Shared server:** sessions are per browser, but they all run on the one free CPU, so many
  simultaneous users slow each other down.

## Local equivalents

- `docker compose up --build`: the same two services on http://localhost:8080.
- `make api` + `make web`: the native development setup.
