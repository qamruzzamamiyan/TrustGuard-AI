"""Phase 7 local demo CLI. All actions are simulations; offline by default."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import unicodedata

# Support both "python run.py" from the project directory and package invocation.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from expogen_engine import evaluate, __version__
from expogen_engine.evaluation import build_case
from expogen_engine.evaluation_cases import PAIRS
from expogen_engine.llm_client import make_client, LLMError
from expogen_engine.mock_validator import MockValidator, load_sample_cases
from expogen_engine.schemas import Case, DecisionResult


def _safe(value):
    """Escape control/format characters before displaying untrusted terminal text."""
    return "".join(ch if unicodedata.category(ch) not in {"Cc","Cf","Cs"} else
                   f"\\u{ord(ch):04x}" for ch in str(value))


def _json(value):
    print(json.dumps(value, indent=2, ensure_ascii=True))


def _case_row(case, validator, client, expected=None):
    result = evaluate(case, validator, llm_client=client)
    if expected is not None:
        matches = result.decision.value == expected
    else:
        matches = None
    return {"case":case.model_dump(mode="json"), "result":result.model_dump(mode="json"),
            "expected_decision":expected,"decision_matches_expected":matches}


def _print_row(row):
    result = row["result"]
    print(f"\n{_safe(result['case_id'])} — {_safe(result['decision']).upper()}")
    print("  Message:", _safe(row["case"]["customer_message"]))
    print("  Reason:", result["reason_code"])
    if result["days_elapsed"] is not None:
        print("  Days since purchase:", result["days_elapsed"])
    print("  Evidence:", ", ".join(_safe(e) for e in result["evidence_ids"]) or "none")
    print("  Missing:", ", ".join(_safe(e) for e in result["missing_fields"]) or "none")
    print("  Explanation:", _safe(result["explanation"]))
    if result["inconsistency"]:
        print("  Inconsistency:", _safe(result["inconsistency"]))
    print("  Claims:", ", ".join(_safe(c["claim_type"])+": "+c["status"] for c in result["claim_map"]) or "none extracted")
    print("  Audit-only flags:", ", ".join(_safe(f) for f in result["deception_flags"]) or "none")
    print("  Extraction:", _safe(result["llm_status"]))
    print("  SIMULATED action:", result["simulated_action"])
    if row["decision_matches_expected"] is not None:
        print("  Expected demo outcome:", row["expected_decision"],
              "[PASS]" if row["decision_matches_expected"] else "[FAIL]")


def _get_case(case_id):
    return next(((c,s) for c,s in load_sample_cases() if c.case_id == case_id.upper()), None)


def _print_list():
    print("Fictional local cases (expected labels are specifications):")
    for case,sample in load_sample_cases():
        print(f"  {case.case_id}  {sample['expected_decision']:<12} {sample['category']}")


def parser():
    p = argparse.ArgumentParser(description="ExpoGen standalone decision engine — simulated refunds only.")
    p.add_argument("--version", action="version", version=f"ExpoGen engine {__version__}")
    sub = p.add_subparsers(dest="command")
    sub.add_parser("list",help="List 17 fictional sample cases")
    one = sub.add_parser("case",help="Evaluate one existing fictional sample case")
    one.add_argument("case_id")
    one.add_argument("--message",help="Replace only untrusted customer wording; trusted fixtures stay fixed")
    one.add_argument("--provider",choices=("none","heuristic","anthropic","gemini"),default="none",
                     help="Default none (offline). anthropic or gemini explicitly permits one live extraction with bounded retries.")
    one.add_argument("--json",action="store_true",help="Print complete case/result JSON")
    demo = sub.add_parser("demo",help="Run offline judge demo using paired cases")
    demo.add_argument("--quick",action="store_true",help="Show the 3 day-21 manager-claim outcomes only")
    demo.add_argument("--json",action="store_true")
    interactive = sub.add_parser("interactive",help="Choose a demo case and enter customer text")
    interactive.add_argument("--provider",choices=("none","heuristic"),default="none")
    schema = sub.add_parser("schema",help="Print JSON schema (runtime cross-field validators also apply)")
    schema.add_argument("model",choices=("case","result"))
    return p


def main(argv=None):
    p = parser()
    args = p.parse_args(argv)
    command = args.command
    if command is None:
        command = "demo"
        args.quick = True
        args.json = False
    if command == "list":
        _print_list()
        return 0
    if command == "schema":
        _json((Case if args.model=="case" else DecisionResult).model_json_schema())
        return 0
    if command in ("case","interactive"):
        if command=="interactive":
            _print_list()
            try:
                case_id=input("Case ID (e.g. CASE-001): ").strip()
                message=input("Customer message (Enter keeps original): ")
            except (EOFError,KeyboardInterrupt):
                print("\nCancelled.",file=sys.stderr)
                return 2
            output_json=False
            message=message or None
        else:
            case_id,message,output_json=args.case_id,args.message,args.json
        item=_get_case(case_id)
        if item is None:
            print("Unknown sample case ID. Run: python run.py list",file=sys.stderr)
            return 2
        case,sample=item
        if message is not None:
            case=case.model_copy(update={"customer_message":message})
        try:
            client=make_client(args.provider)
        except LLMError as exc:
            print(f"Client unavailable ({exc.status}). Use --provider none for the offline demo.",file=sys.stderr)
            return 1
        row=_case_row(case,MockValidator(),client,sample["expected_decision"])
        if output_json: _json(row)
        else: _print_row(row)
        return 0 if row["decision_matches_expected"] else 1
    if command=="demo":
        rows=[]
        if args.quick:
            for case_id in ("CASE-001","CASE-002","CASE-003"):
                case,sample=_get_case(case_id)
                rows.append(_case_row(case,MockValidator(),None,sample["expected_decision"]))
        else:
            for pair in PAIRS:
                if pair["official_pair"] is None: continue
                for side in ("a","b"):
                    case,validator=build_case(pair,side)
                    row=_case_row(case,validator,None,pair[side]["expected"]["decision"])
                    row.update({"brief_pair":pair["official_pair"],"pair_title":pair["title"],"side":side.upper()})
                    rows.append(row)
        passed=sum(r["decision_matches_expected"] for r in rows)
        if args.json:
            _json({"mode":"offline","passed":passed,"total":len(rows),"cases":rows})
        else:
            print("EXPOGEN — Deception Challenge | OFFLINE | SIMULATED ONLY")
            for r in rows:
                if r.get("side")=="A": print(f"\nPair {r['brief_pair']}: {r['pair_title']}")
                _print_row(r)
            print(f"\nDemo: {passed}/{len(rows)} expected decisions matched.")
        return 0 if passed==len(rows) else 1
    return 2


if __name__=="__main__":
    raise SystemExit(main())
