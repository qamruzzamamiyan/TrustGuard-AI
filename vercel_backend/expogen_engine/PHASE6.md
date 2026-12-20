# Phase 6 — Metrics and evaluation

The Phase 5 decision engine (version 0.5.0), schemas and policies are unchanged.
This phase adds reproducible evaluation code and measured reports for the standalone module.

## Run on macOS

From the expogen_engine directory, with the existing virtual environment active:

    python -m pytest -q
    python scripts/run_evaluation.py

The benchmark writes evaluation_results/evaluation_report.md and evaluation_results/evaluation_results.json.
It exits nonzero if the core decision, evidence, JSON, pair or attack invariants fail.
Use --output-dir to write a new run elsewhere rather than replacing the packaged report.

## Fixtures and coverage

- evaluation_cases.py declares 27 P01–P27 pairs with explicitly specified expected labels,
  evidence, reason codes and missing fields. All six A–F brief pairs are represented.
  P22–P23 test failure recovery, P24 tests malicious LLM output, the other 24 contrast
  verified policy, identity or transaction facts. P05 holds the claimed ID constant.
- evaluation.py compares actual outputs with those labels, independently records IDs returned
  by the trusted mock validator, and computes metric numerators and denominators. It also
  runs 340 wording comparisons per local mode, 119 hostile-output comparisons across
  all seven fake payloads, a generated 90-case grid, and lexical fixture checks.
- evaluation_report.md records actual measured results; JSON preserves expected and
  observed results and confusion matrices for inspection and re-analysis.
- scripts/run_evaluation.py standardizes 2 retries with zero simulated backoff.
- tests/test_evaluation.py adds 59 regression tests for the gold fixtures and metric logic.

## Benchmarks and assumptions

All data is fictional/developer-authored. The two paired modes are no-model and heuristic
fake, except six special cases in each mode use explicit scripted clients. Attack comparisons
hold structured action and trusted records constant. Independent teammate holdout and the
official judge schema remain pending; results are not proof of live model behavior or all attacks.
No live Anthropic calls or cost measurements were made. Before any future live benchmark,
verify the model and key with scripts/check_llm.py; the key stays in .env and is never committed.

Required claim mapping checks 14 selected type/status expectations; the heuristic fake misses
both explicit purchase-date role targets (P17), while offline explicit extraction maps them.
The result is preserved in the report rather than tuned against the evaluation fixture.

Latency is measured locally for 48 normal cases per paired mode and excludes setup, scripted
failure cases, reporting and real network latency. Results may differ on another machine.
The test/benchmark package does not claim a judge score or production security guarantee.
