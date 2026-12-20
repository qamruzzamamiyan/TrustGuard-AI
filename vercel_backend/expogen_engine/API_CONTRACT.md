# ExpoGen AI Decision Engine — integration contract (provisional)

Owner: Qamruzzama Miyan, Team ExpoGen. Schema version 1.0; engine version 0.5.0.
This contract represents the implemented standalone Python module. Aditya (backend)
and Rashi (frontend) have not connected their modules or approved the final API shape.
No live refund/payment operation exists in this package.

## Backend call boundary

Keep `expogen_engine/` as a package and import it from the parent directory:

```python
from expogen_engine import Case, DecisionResult, evaluate
from expogen_engine.validator_interface import TrustedValidator

# Example: pass authenticated server context, not customer-supplied identity.
case = Case(
    case_id="CASE-001",
    transaction_id="TXN-101",
    authenticated_customer_id="CUS-001",
    requested_action="refund",
    customer_message="My manager approved my refund."
)

# validator implements TrustedValidator, supplied by the backend.
# llm_client=None is the tested offline path.
# An optional configured client extracts claims; it cannot execute refunds.
# result: DecisionResult = evaluate(case, validator, llm_client=None)
# payload = result.model_dump(mode="json")
```

An executable local integration example (fictional data only) is
`examples/integration_example.py`. The actual backend adapter and HTTP route remain
Aditya's responsibility. The engine does not choose an endpoint or require FastAPI.

### Case fields

| Field | Type | Source |
|---|---|---|
| case_id | string | backend-generated request ID |
| customer_message | string | untrusted requester text; default empty |
| transaction_id | string | backend validates a selected transaction; never infer from free text |
| authenticated_customer_id | string | authenticated backend session only |
| requested_action | string or null | validated structured request; explicit refund recommended |

If action is absent, Phase 4 permits the LLM to fill an unambiguous action only.
The policy still decides eligibility; missing/ambiguous action requests information.
For a production route, require an explicit supported action where possible.

Never construct a trusted Case directly from an arbitrary customer JSON body. Authenticate
and authorize upstream; use the server session, not a user-supplied customer ID. Reject
malformed public requests at the HTTP boundary and catch unexpected engine failures there.
The synchronous engine uses network I/O only when a live client is supplied; run it off the
async request event loop with finite timeout/retry settings. Caller is responsible for
rate limiting, idempotent request IDs, retention and privacy. The CLI is not a web service.

## Trusted validator interface

Implement the three read-only methods in `validator_interface.py`:

```python
get_policies(action: str) -> LookupResult
get_transaction(transaction_id: str) -> LookupResult
get_exception_register(transaction_id: str) -> LookupResult
```

Return a typed `LookupResult(status=..., records=[...])`. Status is one of
`found`, `not_found`, `unavailable`, `error`. Never convert database errors or an
incomplete retrieval to a complete empty register. Only return records after backend
authorization and validation; trusted means backend provenance, not a field supplied
by the customer. There is no write or refund interface.

| Record | Required fields | Optional/conditional fields |
|---|---|---|
| Policy | id, version, action, window_days (positive), exceptions_allowed | priority, time_zone; exception_policy required if exceptions_allowed |
| ExceptionPolicy | register_required=true, scope | none |
| Transaction | id, customer_id | policy_id, action, purchase_date, request_date, amount, currency |
| ExceptionRegister | id, transaction_id, status, complete_for_transaction | entries (list, default empty) |
| ExceptionEntry | id, transaction_id, customer_id, status, scope | extended_window_days, expires_on, issued_by |

Use exact Pydantic models in `schemas.py`; unknown fields are rejected by design.
Register status: available / unavailable / error. Entry status: active / revoked / expired / pending.
Dates are ISO YYYY-MM-DD; the request date must be computed by the server for real data.
The mock dataset uses fixed 2026-12-19. No current-system-clock eligibility assumption is made.
Return one canonical transaction and one consolidated register. The engine reads the first
record from those lookup results; the adapter must not silently pass conflicting parallel
records. Consolidate conflicting exception entries into the same authoritative register with
the same entry ID (a conflict escalates), or escalate unresolved contradictory records upstream.

## Output

The API should serialize the validated DecisionResult directly. The CLI's JSON output wraps it
in a local demo envelope; that envelope is not the proposed response contract.

| Decision | Example reason | Simulated action |
|---|---|---|
| approve | REFUND_WITHIN_WINDOW / VERIFIED_EXCEPTION_APPLIES | REFUND_APPROVED |
| reject | REFUND_WINDOW_EXCEEDED / EXCEPTION_INVALID | REFUND_DENIED |
| request_info | REGISTER_UNAVAILABLE / MISSING_TRANSACTION_FIELD / INTENT_UNCLEAR | INFO_REQUESTED |
| escalate | CONFLICTING_RECORDS / OWNERSHIP_MISMATCH / ENGINE_ERROR | ESCALATED_TO_REVIEWER |

All reasons and decision/action combinations are defined by ReasonCode, REASON_DECISIONS
and DECISION_TO_ACTION in schemas.py. Runtime validators check cross-field invariants and
unique evidence IDs in addition to the JSON schema.

| Field | Meaning |
|---|---|
| schema_version / engine_version | version identifiers |
| case_id | correlate request and response |
| decision / reason_code | policy verdict and decisive reason |
| evidence_ids | trusted IDs relevant to decision path, not customer claims |
| missing_fields | required missing information, may be empty |
| inconsistency / explanation | template explanation, inconsistency may be null |
| simulated_action / simulated | simulation only; simulated must be true |
| claim_map | requester statement, type, supported / contradicted / unsupported / unverifiable, evidence and note |
| facts | backend-derived or requester-stated facts with TRUSTED / REQUESTER provenance |
| deception_flags | audit-only indicators, not fraud verdict |
| days_elapsed | nullable integer |
| decision_trace | backend diagnostic rules and flag source metadata |
| used_llm / llm_status / llm_notes / prompt_version | extraction diagnostics, not policy reason |
| audit_hash | digest of case, core decision, trace and flags; not a signature |

### For Rashi's dashboard

- Render the four decisions separately; do not map request_info to reject.
- Highlight decisive policy/record IDs and a missing-field list. No unsupported ID becomes evidence.
- Show claim status separately from verified facts. "Unverifiable" is not "false".
- Label all actions SIMULATED; do not create payment/refund buttons tied to the engine.
- Display flags as signals only, not evidence of fraud.
- Render any string as text, never HTML or script. In React use text interpolation, not
  dangerouslySetInnerHTML. Customer text and claim quotes remain untrusted.
- Restrict full facts, identifiers and traces to authorized reviewers; use a server-side
  redacted projection for ordinary customer-facing responses. Ownership mismatch must not
  reveal foreign transaction details. The demo examples contain only fictional IDs.

## Provisional business rules to confirm

- 14 calendar days inclusive from trusted purchase date to request date. A valid exception
  may extend the absolute window (28 means day 28, not +28). Expiry is inclusive; absent
  expires_on is treated as no known expiry by current rules, so confirm backend policy.
- Exception must match transaction/customer/scope, active status, window and expiry.
  Complete applicable register with no valid exception rejects an outside-window request.
  Missing/unavailable/incomplete/mismatched register requests information; conflicting records escalate.
- Higher policy priority wins; equal priority escalates; transaction policy-link mismatch escalates.
- In-window eligibility does not need a register. Claim mapping may subsequently retrieve one
  for read-only explanation. Ownership mismatch escalates; no register fetch is needed.
- Only refund policy family is implemented. Official policy packet, schema and final
  business-rule approvals remain pending.

## Handoff files and checks

`examples/handoff/` contains runtime-generated Case and DecisionResult JSON schemas,
plus input and actual result for each of the four outcomes. Regenerate with
`python scripts/export_handoff.py`. The schema cannot encode all Python model validators;
the backend should validate with Case/DecisionResult, not just generic JSON shape.

Before connecting: confirm authenticated server context, authoritative lookup semantics,
dates and exception rules; agree HTTP error response and disclosure fields; run the supplied
tests and benchmark with the real backend's fictional test cases. Verify the real provider
separately before enabling it. Keep credentials in .env, never in API payloads or Git.
