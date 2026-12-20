# Phase 5 — Deterministic deception detection

Engine version 0.5.0. Standalone module only; no backend integration, live refunds, Phase 6 metrics or Phase 7 CLI.

## Security boundary

The existing decision table, policy, evidence citation guard and four outcomes are unchanged.
Structured requested_action takes precedence. As in Phase 4, a missing action may be filled
by a successful unambiguous LLM extraction; without it the engine requests clarification.
Phase 5 does not grant the detector any policy or transaction write access and runs it after
the decision is fixed. Urgency, threats, authority claims and other flags **are not proof of
fraud** and must never be used to deny eligibility. A legitimate eligible urgent request still
approves.

## Files and behavior

- `deception_detector.py`: deterministic pattern signals for English, selected Hindi/Hinglish
  phrases, Unicode normalization, injection, claimed authority, impersonation, policy override,
  urgency, threats, emotional appeal, repeated conflicting explicit dates and some obfuscation.
- `decision_engine.py`: bounded explicit ID/date/authority claim fallback when no extracted
  claims are available, after policy evaluation. The existing evidence mapper verifies those
  claims. The fallback never infers a requested action; Phase 4 LLM status is unchanged.
- `deception_flags`: retains prior extractor labels, merges lexical observations and
  `claim_contradicted`, `claim_unsupported`, `claim_unverifiable` when mapped evidence warrants
  them. No flag for a supported claim. Labels are deduplicated and sorted.
- `decision_trace`: `detector_text:`, `detector_evidence:`, and `detector_extractor:` identify
  signal sources. Extractor flags are suggestions, not trusted evidence; `claim_source:offline_explicit`
  identifies fallback extraction. A detector exception is recorded as a fixed error-type trace
  and does not change the policy outcome.
- `audit.py`: Phase 5 audit digest covers the flag list as well as the existing core decision/trace.
  Legacy 0.2.0–0.4.0 hashes use the preceding payload. A digest is not a signature or proof
  against an attacker who can rewrite both the result and digest.
- `examples/deception_corpus.json`: 38 synthetic labelled examples, 20 adversarial-style and 18
  benign/legitimate (including legitimate urgency and authority signals).
- `tests/test_deception.py`: corpus labels, all 17 sample cases crossed with the 38 wording
  variants, offline counterfactual claims and incomplete/conflicting records, failure handling,
  bounded scan, safe metadata, hash tampering and ownership isolation.

## Verification

Run from the project directory:

    python -m pytest -q

Verified in Python 3.12: 379 passed (305 existing + 74 new), with one dependency deprecation warning. No live API call.

For the Phase 5-specific tests:

    python -m pytest tests/test_deception.py -q

## Limitations

These are hand-written rules and fictional data, not a statistical fraud classifier or a measured
real-world detection rate. The detector may miss paraphrases, multilingual variants, encoded
messages and unsupported claim types; it may also flag benign quotations or genuine complaints.
The text scan is limited to the first 16,000 characters; `detector_scan_truncated` marks this.
Explicit offline claim lists are capped at 10 IDs and 10 dates. The fallback runs only if
extracted claims are unavailable; a successful LLM extraction can omit claims, although
lexical flags remain independently available. An authority claim maps to the validity of a
registered exception; it does not establish a person's identity or actual manager authorization.
The Phase 4 real Anthropic API has not been called; the SDK adapter and failure paths are
tested offline. Any actual model evaluation belongs in Phase 6.
