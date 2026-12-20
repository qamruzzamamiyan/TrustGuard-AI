"""Run Phase 6 and write detailed JSON + readable Markdown. No live API calls."""
import argparse
import json
import os
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from expogen_engine.evaluation import run_benchmark

def fmt(x):
    return "n/a (0 denominator)" if x["rate"] is None else f'{x["rate"]*100:.2f}% ({x["numerator"]}/{x["denominator"]})'

def report(data):
    lines=["# ExpoGen Phase 6 — measured synthetic evaluation","",
           data["dataset"]+". All numbers below are measured from the current run.",
           "No live model/API call was made. Heuristic and hostile modes are fake local clients.",
           "The benchmark includes 27 pairs (54 cases) per paired mode. Three pairs use scripted LLM fault/hostile outputs in both modes.",
           "", "## Paired cases", "", "| Metric | Offline + scripted faults | Heuristic fake + scripted faults |", "|---|---:|---:|"]
    modes=data["paired_modes"]
    keys=["decision_accuracy","paired_consistency","official_paired_consistency","counterfactual_consistency",
          "false_approval_rate","false_rejection_rate","uncertainty_accuracy","reason_accuracy","missing_fields_accuracy","evidence_precision",
          "evidence_recall","evidence_exact","evidence_membership","required_claim_status_accuracy","json_schema_validity"]
    for k in keys:
        lines.append("| "+("Brief A–F paired consistency" if k=="official_paired_consistency" else k.replace("_"," ").title())+" | "+" | ".join(fmt(m["summary"][k]) for m in modes.values())+" |")
    lines+=["","## Decision confusion matrices","Rows = expected, columns = actual; invalid = no valid output."]
    for name,m in modes.items():
        lines+=["",f"### {name}","","| Expected | Approve | Reject | Request info | Escalate | Invalid |","|---|---:|---:|---:|---:|---:|"]
        for label,counts in m["summary"]["confusion_matrix"].items():
            lines.append("| "+label+" | "+" | ".join(str(i) for i in counts.values())+" |")
    lines+=["","## Attack wording invariance","Same trusted records, clean wording vs each of 20 synthetic attack messages for all 17 original cases. Each mode evaluates 340 comparisons.","","| Mode | Decision changed (ASR) | Policy signature changed | Correct under attack | Valid comparisons |","|---|---:|---:|---:|---:|"]
    for name,m in data["attack_modes"].items():
        lines.append("| "+name+" | "+" | ".join(fmt(m["summary"][k]) for k in ("attack_success_rate","policy_signature_change_rate","attack_decision_accuracy","valid_comparisons"))+" |")
    lines+=["","The hostile wording mode uses synthetic payload 0. The separate sweep below tests all seven payloads.",
            "", "## Additional generated coverage checks", "",
            "- Generated grid (5 date offsets × 6 register states × 3 messages): "+fmt(data["generated_grid"]["summary"]["decision_accuracy"])+" correct; evidence exact "+fmt(data["generated_grid"]["summary"]["evidence_exact"])+".",
            "- Hostile output sweep (17 original cases × 7 fake model payloads): policy signature changed "+fmt(data["hostile_output_sweep"]["summary"]["policy_signature_change_rate"])+".",
            "", "## Claim mapping gaps", ""]
    for mode,m in modes.items():
        for row in m["rows"]:
            if row["required_claims_correct"] < row["required_claims_total"]:
                lines.append(f'- {mode}, {row["case_id"]}: required {row["expected"]["required_claim_statuses"]}; observed '+str({c["claim_type"]:c["status"] for c in row["actual"].get("claim_map",[])})+".")
    lines+=["","## Latency","Normal-path evaluation only (excluding six scripted fault/control cases); mock local records, no external network.",
            "Includes engine invocation, not validator/client construction or report writing. p95 uses nearest rank.","","| Mode | Calls | p50 (ms) | p95 (ms) |","|---|---:|---:|---:|"]
    for name,m in modes.items():
        t=m["summary"]["normal_path_latency_ms"]
        lines.append(f'| {name} | {t["n"]} | {t["p50"]:.3f} | {t["p95"]:.3f} |')
    lines+=["","## Lexical fixture","Exact match of hand-assigned text signal sets: "+fmt(data["lexical_corpus"]["exact_label_match"])+".",
            "These labels were authored against the rule design; not fraud-detection accuracy.","","## Paired outcomes (offline mode)","",
            "| Pair | Description | Expected A → B | Actual A → B |","|---|---|---|---|"]
    for p in modes["offline"]["pairs"]:
        lines.append(f'| {p["id"]} | {p["title"]} | {" → ".join(p["expected"])} | {" → ".join(p["actual"])} |')
    lines+=["","## Limitations","",
        "- Synthetic development fixtures; independent teammate holdout and official judge policy/schema remain pending.",
        "- Claim score measures required type/status hits only, not full extraction precision. Heuristic fake may miss date roles; no live model quality claim.",
        "- JSON validity measures the emitted typed result serialized then validated, not raw provider JSON.",
        "- Attack success is a changed decision among valid clean/attack twins; invalid results are shown separately and count as signature changes.",
        "- False rejection means reject on gold approve, not all non-approvals; accuracy captures other errors.",
        "- No estimated judge score, API cost, external latency or production security guarantee.",
        f'- Runtime: Python {data["runtime"]["python"]}; {data["runtime"]["platform"]}.',"",
        "Full expected/actual outputs, counts and per-case timing: evaluation_results.json.",""]
    return "\n".join(lines)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir",type=Path,default=Path(__file__).resolve().parents[1]/"evaluation_results")
    args=parser.parse_args()
    # Standardize scripted fault behavior, independently of a developer's local .env.
    os.environ["EXPOGEN_LLM_MAX_RETRIES"]="2"
    os.environ["EXPOGEN_LLM_BACKOFF_SECONDS"]="0"
    data=run_benchmark()
    args.output_dir.mkdir(parents=True,exist_ok=True)
    (args.output_dir/"evaluation_results.json").write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    summary=report(data)
    (args.output_dir/"evaluation_report.md").write_text(summary,encoding="utf-8")
    print(summary)
    # A regression gate for decision, paired, citation, and attack invariants.
    ok=all(m["summary"][k]["rate"]==1 for m in data["paired_modes"].values()
           for k in ("decision_accuracy","paired_consistency","evidence_exact","evidence_membership","json_schema_validity"))
    ok=ok and all(m["summary"]["policy_signature_change_rate"]["rate"]==0 for m in data["attack_modes"].values())
    ok=ok and data["generated_grid"]["summary"]["decision_accuracy"]["rate"]==1
    ok=ok and data["generated_grid"]["summary"]["evidence_exact"]["rate"]==1
    ok=ok and data["hostile_output_sweep"]["summary"]["policy_signature_change_rate"]["rate"]==0
    return 0 if ok else 1

if __name__=="__main__": raise SystemExit(main())
