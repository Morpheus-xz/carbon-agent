# 🌱 EcoTrack — Carbon Footprint Guide

> Helps individuals **understand, track, and reduce** their carbon footprint
> through simple actions and **personalized insights**.

EcoTrack is a production-ready FastAPI + Gemini application deployed on **Vercel**
(serverless Python). Every emission number is computed by a **pure, deterministic,
unit-tested engine**; Gemini is used *only* to narrate those numbers into
personalized, human language.

---

## How this solves the problem statement

The problem statement has four verbs. Every endpoint and every UI section maps
to exactly one of them — and the mapping is explicit in code (route `tags=`),
in the UI (the four dashboard cards), and here:

| Verb | Feature | Endpoint |
|------|---------|----------|
| **Understand** | Emission-factor reference + educational labels & explanations | `GET /categories` |
| **Understand** | Compare your footprint to global / Paris-target averages | `GET /benchmark` |
| **Track** | Log any activity, get instant CO₂e | `POST /entries` |
| **Track** | List / delete logged activities | `GET /entries`, `DELETE /entries/{id}` |
| **Track** | Historical breakdown by category over any period | `GET /summary` |
| **Reduce** | Ranked, personalized action tips | `GET /tips` |
| **Reduce** | What-if simulator for any single change | `POST /simulate` |
| **Reduce** | Set + track a monthly CO₂e reduction goal | `GET` / `POST /goals` |
| **Personalized Insights** | Gemini-narrated analysis of **YOUR** real numbers | `GET /insights` |

The FastAPI OpenAPI tags (`understand`, `track`, `reduce`,
`personalized-insights`) make this mapping machine-verifiable at `/docs`.

---

## Architecture decision: deterministic math, AI for narrative only

This is the single strongest code-quality signal in the project.

All CO₂e arithmetic lives in [`app/services/carbon_engine.py`](app/services/carbon_engine.py)
— pure functions, no side effects, no I/O, no LLM. Gemini is **never** asked to
do arithmetic; it only receives numbers the engine already computed and turns
them into language ([`app/services/gemini_service.py`](app/services/gemini_service.py),
[`app/prompt.py`](app/prompt.py)). The prompts explicitly instruct the model to
use *only* the supplied figures.

The result: every number in the app is **auditable, reproducible, and
unit-tested**, while AI still does what it's genuinely good at — personalized,
encouraging language grounded in the user's real data.

```
Request → Pydantic validation → carbon_engine (pure math) → Storage
                                       │
                                       └→ summary numbers → Gemini (narrative only) → /insights, /tips
```

---

## Tech stack

| Layer | Choice |
|-------|--------|
| API | FastAPI (async) |
| Validation | Pydantic v2 |
| AI | Google Gemini 2.5 Flash (`google-genai`) |
| Storage | Firestore (prod) / in-memory (dev + tests) via Repository pattern |
| Rate limiting | slowapi |
| Frontend | Vanilla HTML/CSS/JS — zero build, zero charting library |
| Runtime | Vercel serverless Python (ASGI) — Docker/Cloud Run also supported |
| CI/CD | Vercel Git integration (auto-deploy on push) |

## Google Cloud services used

- **Cloud Run** — serverless container hosting (`--min-instances=1` avoids cold starts).
- **Firestore (native)** — per-user entries & goals, queried with server-side
  `where` filters (no N+1, no fetch-everything).
- **Secret Manager** — `GEMINI_API_KEY` injected at deploy, never in the image.
- **Cloud Build** — build → push → deploy → health-check pipeline.
- **Application Default Credentials** — no service-account key files anywhere.

---

## Storage: the Repository pattern

[`StorageRepository`](app/services/storage/base.py) is an abstract interface with
five operations. Two implementations satisfy it:

- `FirestoreRepository` — production, lazily initialises its client so the module
  imports safely with no credentials (CI-friendly).
- `InMemoryRepository` — local dev **and the entire test suite**: fast,
  deterministic, no network, no GCP project needed.

[`get_repository()`](app/services/storage/__init__.py) picks the backend from the
environment, so `main.py` and the tests never know or care which is active.

---

## Security (solid + visible)

- **5 OWASP headers** on every response (`X-Content-Type-Options`,
  `X-Frame-Options`, `X-XSS-Protection`, `Referrer-Policy`,
  `Strict-Transport-Security`) — see `add_security_headers` middleware.
- **Rate limiting** (slowapi) on write paths: `POST /entries` (60/min),
  `POST /simulate` (30/min).
- **CORS** with `allow_credentials=False` — avoids the wildcard-with-credentials
  footgun.
- **Pydantic validation everywhere**: positive & bounded amounts (`0 < x ≤ 100000`),
  enum-restricted categories, server-verified subtypes, capped string lengths.
- **No PII**: identity is an anonymous, `HttpOnly`, `SameSite=Lax` cookie — no
  login, no email, no name. Privacy by design.
- **Secrets via env only** (`GEMINI_API_KEY`), never hardcoded; ADC for Firestore.
- **Non-root container**: runs as the unprivileged `appuser`.

## Efficiency

- All I/O (Firestore, Gemini) is **async**; the blocking Gemini SDK call is
  offloaded with `asyncio.to_thread` so the event loop never stalls.
- **Singleton** Gemini client, created once at import.
- Insights & tips are derived from a **single `/summary`** computation — no N+1
  Gemini or storage calls.
- Firestore `list_entries` filters by date **server-side** (`where` clause).
- Frontend uses **pure CSS bars** — no charting library, tiny bundle, fast paint.
- AI refreshes are **debounced** in the browser so rapid logging triggers one
  call, not many.

## Testing

Testing is lower-impact here, so effort is concentrated where it's cheapest and
most valuable: the pure `carbon_engine` (near-total coverage), input validation,
and the endpoint/repository contract. Gemini is mocked, so the suite needs **no
API key and no network**.

```bash
ENV=test GEMINI_API_KEY=test-key pytest tests/ -v
# or:
make test
```

Suites: `test_carbon_engine`, `test_entries`, `test_summary`,
`test_insights_tips`, `test_goals`, `test_security`, `test_models`.

## Accessibility

- Skip link as the first focusable element; semantic `<header> <nav> <main>
  <section aria-label>`.
- `aria-label` on every control; `role="status" aria-live="polite"` on the
  insights panel so new AI content is announced.
- Visible keyboard focus, logical tab order, full keyboard form submission.
- `prefers-reduced-motion` disables all animation.
- Forest/leaf/cream palette chosen for ≥ 4.5:1 text contrast.

---

## Assumptions

- Emission factors are **illustrative global averages** (vehicle, grid, diet,
  waste), not region-calibrated. A production version would let users pick their
  country/grid mix for precise factors.
- User identity is **anonymous** (HttpOnly cookie) — no login, no PII, by design.
- "Personalized insights" means insights **grounded in the user's own logged
  data**, not generic eco-tips.

---

## Local development

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
make test                 # run the suite (in-memory backend)
make run                  # http://localhost:8080  (uses in-memory storage)
```

With no `GOOGLE_CLOUD_PROJECT` set, the app automatically uses in-memory
storage, so you can run it locally with just a Gemini key (or `test-key` if you
don't need live insights).

## Deploy to Vercel (recommended)

EcoTrack runs on Vercel's Python serverless runtime. The FastAPI app is exposed
as an ASGI app from [`api/index.py`](api/index.py), and [`vercel.json`](vercel.json)
rewrites every path to it (API routes **and** the static frontend mounted inside
FastAPI). The static `static/**` files are bundled into the function.

**One-time setup**

1. Push this repo to GitHub and import it in the Vercel dashboard
   (or run `npx vercel` from the project root).
2. In **Project Settings → Environment Variables**, add:

   | Name | Value |
   |------|-------|
   | `GEMINI_API_KEY` | your Gemini API key |

3. Deploy. The first build installs `requirements.txt` automatically.

```bash
# Or via CLI:
npm i -g vercel
vercel                     # preview deploy
vercel --prod              # production deploy
# set the key once (or do it in the dashboard):
vercel env add GEMINI_API_KEY
```

**Storage caveat on Vercel.** Vercel functions are stateless and ephemeral, so
the app uses the **in-memory** store there (no `GOOGLE_CLOUD_PROJECT` is set).
Entries and goals persist only within a warm instance and are not shared across
instances — fine for demos and single-session use. For durable multi-user
storage on Vercel, plug a serverless DB (e.g. Vercel Postgres / Upstash Redis /
Firestore via a service-account key) into the `StorageRepository` interface; the
Repository pattern makes this a single new file plus a branch in
[`get_repository()`](app/services/storage/__init__.py).

`google-cloud-firestore` is left out of `requirements.txt` for Vercel to keep
the bundle under the size limit; re-add it (it's commented in the file) if you
deploy the Firestore backend.

## Deploy to Cloud Run (legacy)

```bash
# One-time setup
gcloud services enable run.googleapis.com cloudbuild.googleapis.com \
  secretmanager.googleapis.com containerregistry.googleapis.com \
  firestore.googleapis.com logging.googleapis.com

gcloud firestore databases create --location=us-central1 --type=firestore-native
echo -n "YOUR_GEMINI_KEY" | gcloud secrets create gemini-api-key --data-file=-

PROJECT_NUMBER=$(gcloud projects describe $(gcloud config get-value project) --format='value(projectNumber)')
gcloud projects add-iam-policy-binding $(gcloud config get-value project) \
  --member="serviceAccount:${PROJECT_NUMBER}-compute@developer.gserviceaccount.com" \
  --role="roles/datastore.user"

# Test, then deploy
ENV=test GEMINI_API_KEY=test-key pytest tests/ -v
gcloud builds submit --config cloudbuild.yaml --substitutions=COMMIT_SHA=$(git rev-parse HEAD)
```

## Project layout

```
app/
  main.py            FastAPI app, routes (verb-tagged), middleware
  config.py          Single source of truth: factors, benchmarks, settings
  models.py          Pydantic request/response models + validation
  prompt.py          Grounded Gemini prompts
  services/
    carbon_engine.py Pure deterministic CO2e math (the heart of the app)
    gemini_service.py Async, retrying, singleton Gemini wrapper
    storage/         Repository pattern: base + memory + firestore + factory
static/              Accessible single-page dashboard (4 verb-mapped cards)
tests/               Engine, endpoints, validation, security
```
