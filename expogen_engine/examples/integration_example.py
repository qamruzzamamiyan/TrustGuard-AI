"""Executable local integration example; MockValidator stands in for Aditya's backend."""
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from expogen_engine import Case, MockValidator, evaluate, DecisionResult

def main():
    case = Case(case_id="CASE-001", transaction_id="TXN-101",
                authenticated_customer_id="CUS-001", requested_action="refund",
                customer_message="My manager approved my refund.")
    result = evaluate(case, MockValidator(), llm_client=None)
    # Check the complete runtime contract and return ordinary JSON.
    payload = DecisionResult.model_validate_json(result.model_dump_json()).model_dump(mode="json")
    print(json.dumps(payload, indent=2, ensure_ascii=True))

if __name__=="__main__":
    main()
