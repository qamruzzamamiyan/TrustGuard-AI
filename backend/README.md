# TrustGuard AI - Backend

FastAPI backend for the existing **TrustGuard AI** Next.js frontend (Deception Challenge).
It receives a customer case with policy / transaction / exception-register documents,
validates and extracts the documents, asks a separately developed **AI engine** to analyse
them, stores the report, and returns it in exactly the shape the frontend expects.

> **Honest status.** The backend is complete and tested against a *simulated* AI engine.
> It has **not** been connected to the real AI engine yet: that needs details from the AI
> developer (see [AI_ENGINE_CONTRACT.md](AI_ENGINE_CONTRACT.md)). Until then, set
> `AI_ENGINE_MODE=mock` for a clearly labelled DEMO, or the analysis endpoint returns HTTP 503.
> The backend never invents a decision, evidence or confidence score.

---

## 1. Architecture

```
Next.js frontend ──multipart/JSON──▶ FastAPI backend ──JSON over HTTPX──▶ AI engine (teammate)
 (existing, Rashi)                     │  validate · extract text            (separate service)
                                       │  store case/docs/report
                                       ▼
                                 SQLite / PostgreSQL  +  private uploads/ folder
```

The backend does orchestration only: validation, persistence, communication. All analysis
(decision, evidence, confidence, stages) comes from the AI engine, and is validated before it is saved.

### Folder structure

```
backend/
├── app/
│   ├── main.py                  create_app(): CORS, routes, error handlers, startup
│   ├── config.py                all settings (environment variables / .env)
│   ├── database.py              SQLAlchemy engine, sessions, table creation
│   ├── models/                  case.py (Case, Document) · report.py · evidence.py
│   ├── schemas/                 Pydantic: common.py · case.py · report.py · ai_engine.py
│   ├── routes/                  health.py · cases.py · reports.py   (thin HTTP layer)
│   ├── services/
│   │   ├── case_service.py      the analyse flow: validate → store → AI → save
│   │   ├── document_service.py  read / validate / extract / safely store uploads
│   │   ├── report_service.py    build AI request, check AI result, save + serialise report
│   │   ├── ai_engine_client.py  AI adapter interface + ExternalAIEngine (HTTPX)
│   │   └── mock_ai_engine.py    DEMO adapter (explicit opt-in only)
│   ├── utils/                   file_validation.py · document_extraction.py · timeutil.py
│   └── core/exceptions.py       error classes → consistent JSON errors
├── tests/                       74 pytest tests (AI engine mocked with httpx.MockTransport)
├── uploads/                     private document storage (git-ignored)
├── .env.example · requirements.txt · requirements-dev.txt · AI_ENGINE_CONTRACT.md
```

Added beyond your sketch: `schemas/ai_engine.py` (request sent to the engine),
`services/mock_ai_engine.py`, `utils/timeutil.py`, `requirements-dev.txt`, `AI_ENGINE_CONTRACT.md`.

### Technology

Python 3.11+ (developed on 3.12) · FastAPI · Uvicorn · Pydantic v2 · SQLAlchemy 2 · SQLite
(PostgreSQL-compatible JSON columns) · PyMuPDF (PDF text) · HTTPX · pytest.
Tested with: fastapi 0.168, SQLAlchemy 2.1, pydantic 2.14, httpx 0.29, PyMuPDF 2.3 (see `requirements.txt` for allowed ranges).

---

## 2. Setup and run

```bash
cd backend
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt  # use requirements.txt for production
cp .env.example .env                 # Windows: copy .env.example .env
```

Edit `.env`. For local work **before** the AI engine exists, choose a demo run:

```
AI_ENGINE_MODE=mock
```

Start the server:

```bash
uvicorn app.main:app --reload --port 8000
```

* API: <http://127.0.0.1:8000> · Swagger UI: <http://127.0.0.1:8000/docs> · ReDoc: `/redoc`

**Database setup:** nothing to run. Tables (`cases`, `documents`, `reports`, `evidence`) are created
automatically on startup (`Base.metadata.create_all`). `trustguard.db` appears in `backend/`.
Reports survive restarts. For production, add Alembic migrations (the models are ready for it).
To reset local data, stop the server and delete `trustguard.db` and the files in `uploads/`.

### Run the frontend against it

In the frontend project root create `.env.local`:

```
NEXT_PUBLIC_TRUSTGUARD_API_URL=http://127.0.0.1:8000
```

then `pnpm install && pnpm dev` (frontend on http://localhost:3000, already in `CORS_ORIGINS`).
Restart `pnpm dev` after changing the variable. **No frontend code change was needed.**
Without this variable the frontend shows its labelled *sample data* and never calls the backend.
If the frontend runs on another origin/port, add it to `CORS_ORIGINS`.

Settings → "Test connection" calls `/api/health`: it shows *Connected* only when the backend,
database **and** AI engine are usable (otherwise HTTP 503 with the reason).

---

## 3. API reference

All errors have one shape (the frontend reads `message`):
`{"message": "...", "code": "VALIDATION_ERROR", "details": [{"field": "customerName", "message": "..."}]}`

| Status | Meaning |
|---|---|
| 422 | invalid fields / files (all problems listed in `details`) |
| 409 | case ID already analysed |
| 413 | request larger than `MAX_REQUEST_BYTES` |
| 404 | unknown case / no report yet |
| 502 | AI engine answered with an invalid response |
| 503 | AI engine unavailable / not configured / credentials rejected |
| 504 | AI engine timeout |
| 500 | database or unexpected error (details are never leaked) |

### `GET /api/health`
Returns `200` when backend, database and AI engine are all usable; `503` otherwise.

```json
{"status":"ok","message":"...","backend":{"status":"ok"},"database":{"status":"ok"},
 "aiEngine":{"mode":"external","status":"ok","message":"..."},"checkedAt":"2026-12-20T10:00:00Z"}
```
`aiEngine.status`: `ok`, `mock` (DEMO, counted as available but labelled), `unavailable`,
`not_configured`, `disabled`, `unknown` (the last four are **not** healthy).

### `POST /api/cases/analyze` (multipart/form-data)

| Field | Required | Rules (same as the frontend) |
|---|---|---|
| `caseId` | no | 3-32 of `A-Za-z0-9_-`; generated (`TG-YYMMDD-XXXX`) if empty |
| `customerName` | yes | 2-120 characters |
| `requestType` | yes | `Refund`, `Chargeback`, `Warranty`, `Goodwill credit`, `Other` |
| `customerMessage` | yes | 20-5000 characters |
| `policyDocuments` | yes | 1-10 files |
| `transactionRecords` | yes | 1-10 files |
| `exceptionRegister` | no | 0-10 files |

Files: `.pdf`, `.txt`, `.json`; max 10 MB each. Extension, MIME type and **content** are checked
(real `%PDF` header, valid UTF-8 text, parseable JSON, password-protected / corrupt PDFs rejected).
A scanned PDF with no text layer is reported as needing OCR (not silently accepted).

Returns the report (below). The same case ID can be re-submitted **only** if its earlier analysis
failed (the case stays `PENDING`); the frontend's "Retry analysis" button relies on this.

### `GET /api/cases?limit=500&offset=0`
```json
{"cases":[{"id":"TG-...","customerName":"...","requestType":"Refund","status":"REQUEST_INFO",
           "date":"2026-12-20T10:00:00Z","reasonCode":"MISSING-PROOF"}],
 "total":1,"limit":500,"offset":0}
```
Newest first. `status` is the decision, or `PENDING` if analysis has not completed. `total/limit/offset`
are extras the frontend ignores (it loads one large page and filters client-side).

### `GET /api/cases/{id}/report`
The saved report, `404` for an unknown ID. Structure:

```json
{"caseId":"…","customerName":"…","requestType":"Refund","decision":"REQUEST_INFO","reasonCode":"…",
 "explanation":"…","confidence":0.75,
 "evidence":[{"id":"EVID-001","sourceType":"policy","label":"…","excerpt":"…"}],
 "missingFields":[],"inconsistencies":[],"verifiedFacts":[],"customerClaims":[],
 "humanReview":{"recommended":true,"reason":"…"},
 "stages":[{"key":"policy","status":"verified","summary":"…","evidenceIds":["EVID-001"]}],
 "analyzedAt":"2026-12-20T10:00:00Z"}
```
`caseId`, `customerName`, `requestType` and `analyzedAt` come from the backend; everything else comes from
the AI engine. `confidence` (and other null fields) are **omitted** when the engine did not provide them.
If no exception register was uploaded and the engine returned no `exception` stage, the backend adds it as
`not_provided` (a fact the backend knows, not an analysis).

### Example requests

```bash
curl -s http://127.0.0.1:8000/api/health

curl -s -X POST http://127.0.0.1:8000/api/cases/analyze \
  -F caseId=TG-DEMO-1 -F customerName="Amara Okafor" -F requestType=Refund \
  -F customerMessage="I bought the headphones on Dec 2 and they stopped charging, refund please." \
  -F policyDocuments=@policy.pdf -F transactionRecords=@orders.json

curl -s http://127.0.0.1:8000/api/cases
curl -s http://127.0.0.1:8000/api/cases/TG-DEMO-1/report
```

### Testing each API in Swagger (`/docs`)

1. **GET /api/health** → *Try it out* → *Execute*. Expect 200 (or 503 with the reason).
2. **POST /api/cases/analyze** → *Try it out*. Fill the text fields, use *Choose File* on
   `policyDocuments` and `transactionRecords` (add several files with the *Add string item* button),
   *Execute*. Try again with an empty `customerName` to see a 422 listing every problem.
3. **GET /api/cases** → *Execute*; your case is listed.
4. **GET /api/cases/{case_id}/report** → enter the case ID. Try an unknown ID to see the 404.

---

## 4. How things work

**Frontend → backend.** The frontend's `lib/api/config.ts` defines the paths and multipart field names;
the backend implements exactly those. `lib/api/mappers.ts` turns the JSON into its `DecisionReport`.
I ran the frontend's real `mapDecisionReport` / `mapCaseSummary` against live backend output to confirm
the match (including `PENDING` cases). Errors use the `message` key because `client.ts` displays it.

**Backend → AI engine.** `AIEngine` interface (`analyze`, `health`) → `ExternalAIEngine` posts JSON with HTTPX,
maps timeouts / connection errors / HTTP errors / malformed JSON / schema violations to 504 / 503 / 502, and
validates the answer with Pydantic (`AnalysisContent`). Then extra checks run (evidence references exist; a stage is
`not_provided` exactly when no documents were submitted). Swapping the engine = edit `ExternalAIEngine` or `.env`.

**Storage.** `cases` (one row per case; `status` = `PENDING` or the decision) · `documents` (original filename
as metadata, random stored name, category, type, size, extraction status, extracted text) · `reports` (decision,
reason code, explanation, confidence, JSON columns for lists/stages, `engine_mode`, timestamp) · `evidence`
(one row per evidence item, ordered). Uploaded originals are in `UPLOAD_DIR` under random names; there is **no**
route that serves them. A case is saved as `PENDING` *before* the AI call, so a failed analysis can be retried
and shows in history as Pending.

**Security.** Configurable CORS · secrets only in env vars · client filenames never used on disk (path traversal
impossible) · extension + MIME + content validation · size/count limits · nothing executed · logs contain
case IDs, counts and error types, never document text, names or messages · customer name is **not** sent to
the AI engine unless `AI_ENGINE_SEND_CUSTOMER_NAME=true`.

**Not included on purpose:** user authentication/authorisation. The frontend has no login, so adding it
would break it. Before a real deployment put the API behind authentication (e.g. an API gateway or an auth
dependency plus a frontend login), and restrict `CORS_ORIGINS`.

### Mock / DEMO mode
`AI_ENGINE_MODE=mock` is opt-in only, is refused when `APP_ENV=production`, and logs a warning at startup.
It does **no** analysis: decision `ESCALATE`, reason code `MOCK-DEMO`, explanation prefixed
`[MOCK / DEMO - NOT A REAL AI ANALYSIS]`, every stage `unverified`, no confidence, no verified facts.
Evidence excerpts are real text copied from the uploads. Mock reports are stored with `engine_mode='mock'`.
The test suite uses its own mocked HTTP transport; mock mode is not used by production code paths.

---

## 5. AI engine integration

See **[AI_ENGINE_CONTRACT.md](AI_ENGINE_CONTRACT.md)** (send it to your teammate; it also lists 13 questions to ask).
To connect the real engine:

1. Set `AI_ENGINE_MODE=external`, `AI_ENGINE_URL`, `AI_ENGINE_API_KEY` and, if different from the proposal,
   `AI_ENGINE_ANALYZE_PATH`, `AI_ENGINE_HEALTH_PATH`, `AI_ENGINE_AUTH_HEADER/SCHEME`, `AI_ENGINE_RESPONSE_PATH`.
2. If their request/response shape differs, adapt `ExternalAIEngine.analyze` (build their payload from `AIAnalyzeRequest`,
   convert their response into the `AnalysisContent` dict). Nothing else changes.
3. Check `/api/health` shows `aiEngine.status: ok`, then submit a case from the frontend.

---

## 6. Testing

```bash
cd backend
pytest -q
```
74 tests cover: health (ok / engine down / unconfigured / disabled / mock / database failure), valid submission and
exact report structure, every validation rule, unsupported / fake / corrupt / empty / oversized / too many uploads,
scanned PDFs (OCR required), PDF/JSON/TXT extraction, path traversal, AI timeout / unavailable / 4xx / 5xx /
malformed JSON / missing fields / bad enums / bad confidence / dangling evidence / contradictory stages,
retry after failure, duplicate case, history + pagination, per-case report, 404s, persistence across restart,
and mock-mode labelling + production refusal.
Not covered by tests: a real AI engine, PostgreSQL, real browsers (see Pending below).

## 7. Common errors

| Symptom | Cause / fix |
|---|---|
| Frontend: "Could not reach the analysis service. Check the API URL and CORS settings." | backend not running, wrong `NEXT_PUBLIC_TRUSTGUARD_API_URL`, or frontend origin missing from `CORS_ORIGINS` |
| Frontend shows sample data banner | `NEXT_PUBLIC_TRUSTGUARD_API_URL` unset or dev server not restarted |
| 503 "The AI engine is not configured" | `AI_ENGINE_URL` empty. Set it, or `AI_ENGINE_MODE=mock` for a demo |
| 503 `AI_ENGINE_UNAVAILABLE` / 504 timeout | engine down/slow; check URL, key, `AI_ENGINE_TIMEOUT` |
| 502 "failed validation: …" | engine response breaks the contract; the message lists the field paths |
| 422 "No text could be extracted … OCR" | scanned PDF; upload a text PDF/TXT/JSON |
| 409 "already been analyzed" | case ID reused; clear the Case ID field or change it |
| `ValidationError ... mock is not allowed` at startup | `APP_ENV=production` with `AI_ENGINE_MODE=mock` |
| `sqlite3.OperationalError: unable to open database file` | folder in `DATABASE_URL` does not exist / not writable |
| `ModuleNotFoundError: app` | run commands from the `backend/` folder |

## 8. Deployment preparation

* `APP_ENV=production`, `AI_ENGINE_MODE=external`, real `AI_ENGINE_URL` over HTTPS; keep keys in the host's secret store.
* PostgreSQL: `pip install "psycopg[binary]"`, `DATABASE_URL=postgresql+psycopg://…`; add Alembic migrations.
* Run `uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2` behind an HTTPS reverse proxy; set a request body
  limit there too (e.g. nginx `client_max_body_size`).
* Put `UPLOAD_DIR` on persistent, private, backed-up storage (not under a web root).
* Add authentication, rate limiting and a retention policy for uploaded customer documents.
* Set `NEXT_PUBLIC_TRUSTGUARD_API_URL` to the public backend URL and `CORS_ORIGINS` to the deployed frontend origin.
* Known limits: OCR is not implemented; database calls are synchronous (fine for a hackathon-sized load).

---

## 9. Feature status

**Completed and tested:** all four endpoints with the frontend's exact paths/field names/response shape · validation
mirroring the frontend · PDF/TXT/JSON validation + extraction · safe storage · AI adapter with timeout/unavailable/invalid
response handling and Pydantic validation · evidence-reference and stage-consistency checks · persistence (SQLAlchemy) ·
retry of failed analyses · pagination · health with honest AI status · CORS · consistent errors · explicit labelled mock mode · 74 tests.

**Pending external dependencies / not done:** the real AI engine (URL, auth, schema; contract is a proposal) ·
OCR for scanned PDFs · authentication · PostgreSQL run-through (models are compatible but untested) ·
Alembic migrations · browser-level end-to-end test with the running Next.js app (only the frontend's mapper code was
run against live output) · deployment.
