"""Test builders: create trusted records in code so edge cases need no data files."""
import copy

from expogen_engine import Case, InMemoryValidator, evaluate

POLICY = {"id": "POL-001", "version": "1.0", "action": "refund", "priority": 10,
          "window_days": 14, "exceptions_allowed": True,
          "exception_policy": {"register_required": True, "scope": "refund"}}


def txn(**over):
    base = {"id": "TXN-900", "customer_id": "CUS-900", "policy_id": "POL-001", "action": "refund",
            "purchase_date": "2026-11-28", "request_date": "2026-12-19"}   # 21 days
    base.update(over)
    return base


def entry(**over):
    base = {"id": "EXC-900", "transaction_id": "TXN-900", "customer_id": "CUS-900",
            "status": "active", "scope": "refund", "extended_window_days": 28,
            "expires_on": "2026-12-31", "issued_by": "MGR-FICTIONAL-01"}
    base.update(over)
    return base


def register(entries=None, **over):
    base = {"id": "REG-900", "transaction_id": "TXN-900", "status": "available",
            "complete_for_transaction": True, "entries": entries or []}
    base.update(over)
    return base


def run(transaction=None, reg="default", policies=None, session="CUS-900", action="refund",
        message="", validator_kwargs=None, claims=None, validator=None, llm=None):
    transaction = transaction if transaction is not None else txn()
    if reg == "default":
        reg = register()
    validator = validator or InMemoryValidator(
        policies=copy.deepcopy(policies if policies is not None else [POLICY]),
        transactions=[copy.deepcopy(transaction)],
        registers=[copy.deepcopy(reg)] if reg else [],
        **(validator_kwargs or {}))
    case = Case(case_id="CASE-T", customer_message=message, transaction_id=transaction.get("id", "TXN-900"),
                requested_action=action, authenticated_customer_id=session)
    return evaluate(case, validator, llm_client=llm, claims=claims)
