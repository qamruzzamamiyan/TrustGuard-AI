# Integration notes

## API contract
| Method | Endpoint | Purpose |
|---|---|---|
| GET | /api/health | API, SQLite and engine health |
| GET | /api/fixtures | 17 server-owned fictional record sets |
| POST | /api/cases/analyze-fixture | Strict JSON intake; calls the actual Phase 7 evaluator |
| GET | /api/cases | Persisted case history and pagination |
| GET | /api/cases/{id}/report | Persisted report and engine diagnostics |
| POST | /api/cases/analyze | Approved structured document upload in local mode; original protocol in external modes |

The frontend reads uppercase decisions from Aditya's report schema. Raw ExpoGen diagnostics preserve the original lowercase decision and exact claim statuses. The report uses evidence IDs from ExpoGen and validates dangling references. SQLAlchemy saves the report, evidence rows and JSON diagnostics in a single transaction. Health checks use the backend's own database query and the in-process engine adapter. The dashboard derives recent decision activity from persisted case summaries.

## Trust boundaries
- The default startup binds both servers to loopback, uses development mode and creates a dedicated SQLite database.
- All fixture and preapproved demo records are fictional and server-controlled. Fixture selection represents a demo context, not a real authenticated user.
- Customer message is untrusted. Names are display labels, not authenticated identities.
- Local upload accepts exact operator-approved bundles of structured records. Unapproved, mixed, incomplete or malformed files are blocked. The original multipart path is retained for alternate engine modes.
- Live Gemini claim extraction is optional; no payment is executed, and no real business case is adjudicated.
- No static frontend decision fallback is used when the integrated API fails.
- Production use requires authentication/authorization, real trusted-record adapters, database migrations and security review.

## Files modified for integration
Backend app factory, routes, configuration, engine adapter, report schema/model/service and new fixture service/projection; frontend API route selection and display wording; startup, tests and README. Phase 7 engine source is unchanged. The in-memory temporary bridge is removed.


Phase 9 adds the Gemini REST adapter, optional .env configuration, report provider/model metadata and live extraction smoke script. The API only receives the synthetic customer message. Server-side verified-record rules and evidence checks are unchanged.

Phase 10 uses the existing multipart upload, validation, extraction, and persistence infrastructure. The new adapter requires exact SHA-256 match for the whole bundle with operator-bound case identity; strict typed parsing and duplicate record rejection prevent ambiguous provenance. The upload path persists source documents and source hashes with the unchanged engine result. Hash matching verifies integrity against the local manifest, not source authenticity; no production identity, OCR or payment integration is provided.
