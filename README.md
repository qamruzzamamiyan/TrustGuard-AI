# TrustGuard AI — ExpoGen team integration

All three team modules in one project:
- Qamruzzama Miyan: Phase 7 Python decision engine (`expogen_engine/`).
- Aditya: FastAPI API, SQLAlchemy database, reports, uploads, tests (`backend/`).
- Rashi: Next.js dashboard, intake, analysis, reports and analytics (root `app/`, `components/`, `lib/`).

## Run on macOS

Extract this ZIP into a **new** directory. Open Terminal in the extracted project root, where `package.json` and `backend/` are visible. Python 3.11+ and compatible Node.js/pnpm are required.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-bridge.txt
pnpm install --frozen-lockfile
bash scripts/start-local.sh
```

Open **http://localhost:3000**. FastAPI docs: http://127.0.0.1:8000/docs. Stop both servers with Ctrl+C. Restart using `bash scripts/start-local.sh`. Reports remain in `.local-data/trustguard.db`; no real customer data should be entered.

## Demo

Choose New Case, then a fictional record set. Change the customer message freely, but it cannot replace server-controlled facts. The engine runs locally by default; Gemini is optional for live claim extraction. The four examples:
- CASE-001 → REJECT
- CASE-002 → APPROVE
- CASE-003 → REQUEST_INFO
- CASE-009 → ESCALATE

All outcomes are simulations. The report includes evidence IDs, claim status, reason codes, missing fields, decision trace, deception flags, engine audit hash and simulated action. No confidence score is invented.

## Architecture

Browser → Next.js proxy → Aditya's FastAPI → Qamruzzama's ExpoGen evaluator → SQLAlchemy → SQLite → Rashi's report and history. The former temporary in-memory bridge is no longer used.

The adapter accepts only a case ID, fixture ID, display name, Refund request type and untrusted customer message. `MockValidator` supplies the 17 server-owned fictional record sets. SQLAlchemy stores reports including raw engine diagnostics. Built-in cases are seeded once; repeated identical submissions return the saved report and mismatched duplicate IDs return 409.

Aditya's original multipart upload API is retained for external/mock/disabled engine configurations; external mode requires a separately configured trusted engine. Local mode supports a separate operator-approved upload flow (Phase 10 below). Unapproved files are rejected; the project does not authenticate real users or execute payments. Live Gemini claim extraction is opt-in; production operation remains disabled. Use a fresh database: the integrated report schema adds a diagnostics column, and no migration of existing Aditya databases is provided.

## Tests

```bash
source .venv/bin/activate
EXPOGEN_PROVIDER=none python -m pytest -q expogen_engine/tests
(cd backend && EXPOGEN_PROVIDER=none PYTHONPATH="$PWD:$PWD/.." python -m pytest -q tests)
pnpm exec tsc --noEmit
pnpm build
```

Optional browser smoke test: install Playwright and Chromium, run both servers, then `python scripts/smoke_ui.py`.

See `INTEGRATION.md` for endpoints and scope. Aditya's original standalone documentation is retained under `backend/`; the integrated workflow above supersedes its standalone startup instructions.

## Phase 9 — Gemini API

Create a key at https://aistudio.google.com/apikey. In the project root:

```bash
cp .env.example .env
nano .env
```

Paste the key into `GEMINI_API_KEY=` and save (Ctrl+O, Enter, Ctrl+X). Do not share the key or commit the .env file. Default model: `gemini-3.1-flash-lite`; adjust `GEMINI_MODEL` to one your account can access. API usage is subject to account quota/billing.

```bash
source .venv/bin/activate
python -m scripts.check_gemini
bash scripts/start-local.sh
```

Only synthetic customer-message text is sent to Gemini. Server-owned policy, transaction and exception records, name field and API key never appear in the prompt. Gemini's JSON is locally validated and grounded; deterministic policy rules still make the decision. Report diagnostics distinguish Gemini live extraction from offline fallback. Built-in seeded history stays offline. A fresh case ID is needed when switching providers so that the previous idempotent report does not mask a live extraction.

If the check fails, inspect the status (not_configured / timeout / unavailable / invalid_output). Confirm the key and model access in Google AI Studio. Set `EXPOGEN_PROVIDER=none` in .env and restart to disable live calls. No real customer messages should be used in this demo.

## Phase 10 — Approved document uploads

The app now accepts actual files through the **New Case → Source mode → Approved document upload** option. Use synthetic data only.

1. Choose one folder inside `demo_uploads/`.
2. Upload its `policy.pdf` in Policy documents, `transaction.json` in Transaction records, and `exception.txt` in Exception register if present.
3. Enter a demo name and customer message (at least 20 characters). Click Analyze request.
4. The report shows the decision, original evidence IDs, approved filenames and SHA-256 digests.

| Folder | Expected outcome |
|---|---|
| 01-reject | REJECT |
| 02-approve | APPROVE (valid exception) |
| 03-request-info | REQUEST_INFO (unavailable exception register) |
| 04-escalate | ESCALATE (contradictory dates; no exception file) |

File integrity alone is not proof of authenticity. Each bundled demo set is preapproved, and trust is derived from the complete approved set of hashes, categories, formats and operator-set transaction/customer context. Mixing bundles, changing bytes, omitting an approved file or adding files fails with HTTP 422. Only the customer message can be passed to Gemini; the documents are parsed locally. A successful analysis stores files and metadata in Aditya's database/storage and reports the evidence.

### New source bundles (local operator only)

Use the structured schema shown in the demo documents: JSON objects with `policies`, `transactions`, or `registers` arrays. JSON, UTF-8 TXT containing JSON, and text-based PDFs containing only that structured JSON are supported. Arbitrary prose documents and scanned PDFs must be manually normalized/reviewed by the operator; OCR and automatic prose-to-trusted-fact extraction are **not** implemented. The operator must independently review authenticity, completeness, dates, and the authenticated demo customer identity, then register files from the command line:

```bash
PYTHONPATH=backend:. python -m scripts.approve_bundle \
  --id MY-DEMO-01 --transaction-id TXN-106 --customer-id CUS-006 \
  --policy path/to/policy.json --transaction path/to/transaction.json \
  --exception path/to/exception.json --confirm-reviewed
```

Replace the paths and IDs with your reviewed synthetic dataset. Omit `--exception` only if the reviewed bundle has no register; the engine does not infer confirmed absence from a missing file. The approval manifest is stored at `.local-data/approved-bundles.json`; there is no upload/web endpoint to approve files. Run the CLI from the project root, then upload the exact registered files. Approvals are manually trusted, not cryptographically signed by the source issuer, and cannot be used as production authentication. Do not expose this local server or use real customer data.

The original built-in scenario mode remains available. No database migration is needed from Phase 9 because diagnostics reuse the existing JSON column. For a new extracted copy, you can keep your previous private .env locally; do not commit it.
