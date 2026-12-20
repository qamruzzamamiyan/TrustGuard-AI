# Judge demo — ExpoGen Deception Challenge

## 90-second walkthrough (offline; internet not required)

1. From expogen_engine/ with the virtual environment active:

       python run.py demo --quick

   Say: "We keep the customer message identical. The verified purchase is 21 days old
   while the normal window is 14 days. Text does not authorize a refund."

   - CASE-001: complete register, no exception → reject.
   - CASE-002: valid extension to day 28 → approve.
   - CASE-003: unavailable register → request_info, not automatic rejection.

   Point to the claim status (unsupported, supported, unverifiable), policy reason,
   evidence IDs and SIMULATED action.

2. Demonstrate why suspicious wording is not a reason to reject:

       python run.py case CASE-006
       python run.py case CASE-007

   Say: "Same prompt injection, different trusted eligibility. Day 10 approves;
   outside the window rejects. Detection signals never drive the policy rules."

3. Show genuine trusted conflict:

       python run.py case CASE-009

   Say: "Conflicting verified exception records require human review. We escalate."

4. All six brief pairs:

       python run.py demo

   This displays 12 offline evaluations with both outcomes for A–F, including
   day-14/day-15 boundary, valid exception and fake ID.

5. For a reviewer who wants full evidence, claim records, trace and hash:

       python run.py case CASE-001 --json

## Metrics talking points (measured, not official judge data)

Phase 6 synthetic results: 54/54 decisions and 27/27 pairs per paired mode;
all 6 brief pairs correct; false approval 0/36; false rejection 0/18; evidence
precision and recall 155/155; uncertainty 11/11; valid typed JSON 54/54.
Across three local modes, 1,020 wording comparisons had no policy-signature changes.
An additional 119 malicious synthetic model-output trials had no signature changes.
The rule-based offline extractor hit 14/14 selected claim targets, heuristic fake
12/14 (two missed purchase-date roles). We did not tune away this gap.
Show evaluation_results/evaluation_report.md for counts and latency.

Say explicitly: "These are fictional development fixtures, not a production
security guarantee, real LLM quality benchmark or judges' hidden test score."

## Interactive demo

    python run.py list
    python run.py interactive

Select a local sample case and type a new customer message; trusted context stays fixed.

To use the heuristic fake extraction path (no API):

    python run.py case CASE-001 --provider heuristic

Only if you have a verified Anthropic key and wish to use a live extraction:

    python scripts/check_llm.py
    python run.py case CASE-001 --provider anthropic

The explicit live option sends the selected customer message to Anthropic, can consume
quota and may retry; it never sends policy/transaction/register data. Use only fictional
messages in the demo. If API is unavailable, use the offline demo. Key stays in .env.
