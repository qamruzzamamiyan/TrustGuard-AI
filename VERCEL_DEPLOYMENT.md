# TrustGuard AI — Phase 10, Vercel deployment edition

This is Phase 10 (not Phase 11), retaining the original offline engine, 17 fictional fixture cases, four approved upload bundles, Gemini extraction, evidence and all four simulated decisions. Both app services run on Vercel; PostgreSQL is supplied by Neon via Vercel Marketplace. No Render or continuously running VM is required. Serverless cold starts and database wake-up delays are still possible.

## 1. Update your existing GitHub repo

Save a backup of your existing project first. Download the ZIP to Downloads and run:

```zsh
cd ~/Downloads/TrustGuard_Phase10
unzip -o ~/Downloads/TrustGuard_ExpoGen_Phase10_Vercel.zip
cd trustguard_expogen
git status
git add -A
git diff --cached --stat
git status --short
git commit -m "Deploy Phase 10 on Vercel with persistent reports"
git push -u origin HEAD
```

Before committing, make sure no .env files containing your key, .local-data, database, uploads from real users, .venv or node_modules appear in the staged list. The archive has a matching trustguard_expogen/ folder; it doesn't contain or replace your .git, local .env or local database. If your existing location differs, extract into its parent directory instead. Do not force push.

## 2. Backend project

1. Sign into https://vercel.com/dashboard with access to your GitHub account.
2. Add New → Project → Import your TrustGuard-AI repository.
3. Set project name (example: trustguard-api), Root Directory **vercel_backend**, Framework Preset **FastAPI** (auto-detected). Leave build/install settings at defaults and enable Fluid Compute. Do not select Next.js for this project.
4. Create a Neon PostgreSQL database via Vercel Marketplace Storage, connect it to the backend project and ensure Production has DATABASE_URL, preferably Neon's pooled URL with sslmode=require. Use a **new empty database**; local SQLite data is not migrated. If the project is created before database/env setup, redeploy after configuring.
5. Generate a unique service token locally using `openssl rand -hex 32`. Store it privately and use the exact same value on both projects.

Set these **backend** project environment variables (Production):

| Variable | Value |
| --- | --- |
| DATABASE_URL | Neon connection string (postgresql://... with sslmode=require) |
| TRUSTGUARD_SERVICE_TOKEN | generated random 64-character hex token |
| EXPOGEN_PROVIDER | gemini |
| GEMINI_API_KEY | your existing Gemini API key |
| GEMINI_MODEL | gemini-3.1-flash-lite (same model as Phase 10; choose an accessible model if your account requires it) |
| EXPOGEN_LLM_TIMEOUT_SECONDS | 15 |
| EXPOGEN_LLM_MAX_RETRIES | 1 |
| EXPOGEN_LLM_BACKOFF_SECONDS | 0 |

Deploy/redeploy. Use the backend's **production** URL, not its preview URL. The backend endpoint is intentionally not accessible to the public without its service token. A 401 at /api/health without the token is expected once configured. Do not paste the token into URLs, GitHub, screenshots or clients. A missing database or token causes 503. On the first authorized request the database tables and 17 fixture reports are created under a transaction lock. No writes to the Vercel filesystem are necessary for persistence.

## 3. Frontend project

Import the **same repository again** as a separate Vercel project:
- Name: trustguard-ai (or available alternative)
- Root Directory: repository root (leave default)
- Framework Preset: Next.js
- Install/Build command: defaults; pnpm-lock.yaml identifies pnpm. Enable Fluid Compute.
- If a preview URL is protected by Vercel, use the production URL instead.

Set these **frontend** environment variables (Production):

| Variable | Value |
| --- | --- |
| TRUSTGUARD_HOSTED | 1 |
| TRUSTGUARD_BACKEND_URL | https://YOUR-ACTUAL-BACKEND-PROJECT.vercel.app |
| TRUSTGUARD_SERVICE_TOKEN | same private value as backend |
| DEMO_USERNAME | judge (or your preferred username) |
| DEMO_PASSWORD | unique password of at least 16 characters |

Do NOT set NEXT_PUBLIC_TRUSTGUARD_API_URL (leave unset); it bypasses the same-origin relay and disables fixture mode. Do not set NEXT_PUBLIC_TRUSTGUARD_MODE=sample. Do not set NEXT_PUBLIC_ secrets or put the Gemini key on the frontend.

Deploy/redeploy and open the production URL. Enter your demo username and password at the browser authentication prompt. Share the frontend URL and demo credentials privately with judges, never share the backend service token or Gemini key. The frontend API route sends the service token server-to-server. Backend endpoints reject direct unauthenticated use. Basic auth is suitable for this private fictional hackathon demo, not a multi-tenant production system.

## 4. Check deployed app

- Visit /settings: database and backend should be connected. Gemini configured does not independently verify live availability.
- New case → Built-in demo scenario → select a fixture → submit → confirm decision and evidence.
- Approved document upload → upload the files together from demo_uploads/02-approve → use a new case ID and message "My manager approved my refund. Please process it." Expected APPROVE; check diagnostics for Gemini live extraction (if Gemini fails, original Phase 10 offline fallback remains explicitly labelled).
- Repeat for 01-reject, 03-request-info, 04-escalate. Altered and incomplete bundles must be blocked.
- Refresh the previous report, and repeat after redeploying API; the report should still be available from the same Neon database.
- Vercel's default request body ceiling is 4.5 MB. The app caps total source files at 3 MiB (and the relay at 4 MiB) to reserve multipart overhead. The four demo bundles fit.
- A new approved bundle requires offline operator review and updating vercel_backend/demo_uploads/manifest.json in Git plus redeploy. Arbitrary documents are not trusted by upload. Only test with fictional customer data.

## Local development

The original Phase 10 backend and engine remain available using their original startup commands. On localhost, with TRUSTGUARD_HOSTED unset, the Next API relay uses TRUSTGUARD_ENGINE_URL (defaults to http://127.0.0.1:8000) and does not require a demo login. The frontend uses the common 3 MiB combined upload limit. The hosted backend is a self-contained copy to support Vercel's separate project root; if changing engine logic later, update both engine copies, and both backend copies where applicable.

## Verification scope

The cloud backend test runs locally with SQLite as a test-only injected configuration, tests auth, 17 fixtures, all four approved upload decisions, tampering, database storage of original uploaded bytes, and retrieving reports after a new application instance. The actual deployed backend accepts only PostgreSQL configuration. The Next.js production build was checked locally. Live PostgreSQL, Vercel runtime deployment, and Gemini calls in the cloud require your actual config and must be checked following deployment.

Official references:
- https://vercel.com/docs/frameworks/backend/fastapi
- https://vercel.com/docs/functions/limitations
- https://vercel.com/docs/postgres

The local production-build relay smoke test also passed: unauthenticated frontend and direct backend requests returned 401; authorized fixture and health requests returned 200; a real multipart approved bundle through the same-origin relay returned APPROVE and its report was retrievable; cross-origin POST was rejected with 403.
