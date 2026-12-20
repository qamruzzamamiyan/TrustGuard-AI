# Phase 7 — Standalone delivery and handoff

Release includes all Phase 1–6 source, fixtures, tests and the measured Phase 6 report.
New: run.py CLI, package entry point, demo guide, provisional integration contract,
runtime JSON schema export, four sample case/result pairs, executable integration example,
tested top-level dependency versions, and 23 new CLI/handoff regression tests.

Verification: Python 3.12 / Linux, 461 passed, one pytest dependency deprecation warning,
zero failures. Phase 6 benchmark remains synthetic; core decision rules, schemas, data,
and policy configuration are unchanged. Package version now matches the existing runtime
engine version (0.5.0); Phase 7 is a delivery milestone, not a new policy version.

## Acceptance checklist

- [x] 17 fictional original cases accessible by CLI
- [x] Three identical-message day-21 demo outcomes: reject, approve, request_info
- [x] All six brief pairs and 12 demo decisions
- [x] JSON output and four valid sample responses with audit hashes
- [x] Interactive customer-message replacement, trusted fixtures unchanged
- [x] Offline default; explicit live option only for a single local sample case
- [x] Runtime schemas and proposed integration interface
- [x] Reproducible Phase 6 benchmark, all regression tests
- [ ] Verify actual Anthropic key/model and live extraction quality/latency
- [ ] Confirm judge schema and official policy rules
- [ ] Implement real backend adapter, UI and end-to-end team integration
- [ ] Evaluate independent held-out cases from a teammate

No real refund, transaction write, payment capability, web server, team integration,
or official judge score is claimed. The dependency file requirements-tested.txt lists
the top-level library versions used during testing; it is not a full dependency lock.
