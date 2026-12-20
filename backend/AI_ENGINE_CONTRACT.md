# TrustGuard AI - proposed AI engine integration contract

**Status: PROPOSAL.** This describes what the backend sends and what it expects
back. Nothing here is implemented by the AI engine yet. Any part can change:
paths, auth and the response envelope are configuration (`.env`), and
`ExternalAIEngine` in `app/services/ai_engine_client.py` is the single place to
adapt anything else.

## 1. Analyze

`POST {AI_ENGINE_URL}{AI_ENGINE_ANALYZE_PATH}` (default `/analyze`), `Content-Type: application/json`

Auth (optional): `{AI_ENGINE_AUTH_HEADER}: {AI_ENGINE_AUTH_SCHEME} {AI_ENGINE_API_KEY}`
(default `Authorization: Bearer <key>`).

### Request body

```json
{
  "caseId": "TG-261220-AB12",
  "customerName": "Only present if AI_ENGINE_SEND_CUSTOMER_NAME=true",
  "requestType": "Refund",
  "customerMessage": "Full customer message text",
  "policyDocuments": [
    {
      "documentId": "POL-1",
      "filename": "refund-policy.pdf",
      "fileType": "pdf",
      "extractionStatus": "ok",
      "truncated": false,
      "text": "[Page 1]\nRefunds are allowed within 30 days ..."
    }
  ],
  "transactionRecords": [
    { "documentId": "TRA-1", "filename": "orders.json", "fileType": "json",
      "extractionStatus": "ok", "truncated": false, "text": "{ ... pretty-printed JSON ... }" }
  ],
  "exceptionRegister": []
}
```

* `requestType` is one of: `Refund`, `Chargeback`, `Warranty`, `Goodwill credit`, `Other`.
* `fileType`: `pdf` | `txt` | `json`. PDF text carries `[Page N]` markers.
* `extractionStatus`: `ok`, or `ocr_required` (scanned PDF, `text` is empty).
* `truncated: true` means the text was cut at `MAX_TEXT_CHARS_PER_DOCUMENT`.
* `exceptionRegister` is an empty list when none was uploaded.
* The customer message is an **unverified claim**, not a fact.

### Response body (HTTP 200)

```json
{
  "decision": "APPROVE | REJECT | REQUEST_INFO | ESCALATE",
  "reasonCode": "MISSING-PROOF",
  "explanation": "Explanation supported by the evidence below.",
  "confidence": 0.75,
  "evidence": [
    { "id": "EVID-001", "sourceType": "policy", "label": "Refund Policy s4.2", "excerpt": "..." }
  ],
  "missingFields": [],
  "inconsistencies": [
    { "description": "...", "customerStatement": "...", "recordStatement": "...", "evidenceId": "EVID-002" }
  ],
  "verifiedFacts": [ { "statement": "...", "evidenceId": "EVID-001" } ],
  "customerClaims": [ { "statement": "...", "status": "verified | unverified | contradicted", "evidenceId": "EVID-003" } ],
  "humanReview": { "recommended": true, "reason": "..." },
  "stages": [
    { "key": "policy", "status": "verified", "summary": "...", "evidenceIds": ["EVID-001"] },
    { "key": "transaction", "status": "unverified", "summary": "...", "evidenceIds": [] },
    { "key": "claim", "status": "unverified", "summary": "...", "evidenceIds": [] },
    { "key": "exception", "status": "not_provided", "summary": "...", "evidenceIds": [] }
  ]
}
```

Rules the backend enforces (a violation returns HTTP 502 to the frontend and nothing is saved):

| Field | Rule |
|---|---|
| `decision` | exactly one of the four values |
| `reasonCode`, `explanation` | non-empty strings |
| `confidence` | optional, number 0..1. **Omit it if the engine has no real score.** |
| `evidence` | required list; `id`s unique; `sourceType` in `policy`, `transaction`, `exception`, `customer_claim` |
| `humanReview` | required object with boolean `recommended` |
| `stages` | at least one; `key` in `policy`, `transaction`, `claim`, `exception` (each once); `status` in `verified`, `unverified`, `contradicted`, `not_provided`, `error` |
| evidence references | every `evidenceId` / `evidenceIds` entry must exist in `evidence` (switch off with `AI_ENGINE_STRICT_EVIDENCE_REFS=false`) |
| `not_provided` | must be used for a stage exactly when no documents were submitted for it (policy / transaction / exception) |

Extra fields are ignored. `inconsistencies` and `verifiedFacts` may also be plain strings.
Unsupported claims should be `unverified`, **not** `contradicted`: only a conflict with an official record is a contradiction.

### Errors the backend understands

| Engine behaviour | Backend response to frontend |
|---|---|
| connection refused / DNS error | 503 `AI_ENGINE_UNAVAILABLE` |
| HTTP 5xx, 429, 401, 403 | 503 `AI_ENGINE_UNAVAILABLE` |
| no answer within `AI_ENGINE_TIMEOUT` seconds | 504 `AI_ENGINE_TIMEOUT` |
| other HTTP 4xx | 502 `AI_ENGINE_INVALID_RESPONSE` |
| not JSON / schema violation / unknown enum | 502 `AI_ENGINE_INVALID_RESPONSE` |

## 2. Health (optional but recommended)

`GET {AI_ENGINE_URL}{AI_ENGINE_HEALTH_PATH}` (default `/health`). Any 2xx = healthy.
Set `AI_ENGINE_HEALTH_PATH=` (empty) if the engine has none; the backend then reports the
engine as `unknown`, which counts as **not healthy**.

## 3. What to ask the AI developer

1. Base URL (local and deployed) and whether it is HTTP or HTTPS.
2. Analyze path and health path (or confirmation there is no health endpoint).
3. Authentication method (header name, scheme, key) and how to get a key.
4. Is the request body above acceptable? If not, their exact request schema.
5. Their exact response schema; is it wrapped in an envelope (e.g. `result`)?
6. Do they need `customerName`? (Default: not sent, for privacy.)
7. Typical and worst-case response time (backend timeout is 60 s, the browser's is 90 s).
8. Maximum input size they accept (backend truncates each document at 200 000 characters).
9. Do they return real `confidence` values, and how are they computed? (Otherwise omit the field.)
10. Evidence IDs: do they generate unique `EVID-xxx` IDs and keep every reference consistent?
11. How do they treat scanned PDFs (`ocr_required`)? Do they do their own OCR?
12. Which `reasonCode` values exist (the frontend's Analytics page groups by them)?
13. Their error format and status codes for bad input vs. internal failure.
