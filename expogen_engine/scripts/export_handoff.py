"""Export the runtime JSON schemas and four real offline demo outputs."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from expogen_engine import Case, DecisionResult, MockValidator, evaluate
from expogen_engine.mock_validator import load_sample_cases
from expogen_engine.audit import verify_audit_hash

def export(directory):
    directory.mkdir(parents=True,exist_ok=True)
    def write(name,obj):
        (directory/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    write("case.schema.json",Case.model_json_schema())
    write("decision_result.schema.json",DecisionResult.model_json_schema())
    cases={c.case_id:c for c,_ in load_sample_cases()}
    for name,case_id in (("reject","CASE-001"),("approve","CASE-002"),
                         ("request_info","CASE-003"),("escalate","CASE-009")):
        case=cases[case_id]
        result=evaluate(case,MockValidator())
        assert result.decision.value==name and result.simulated and verify_audit_hash(case,result)
        write(f"{name}.case.json",case.model_dump(mode="json"))
        write(f"{name}.result.json",result.model_dump(mode="json"))

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir",type=Path,default=Path(__file__).resolve().parents[1]/"examples/handoff")
    args=parser.parse_args()
    export(args.output_dir)
    print(f"Exported schemas and four simulation examples to {args.output_dir}")
