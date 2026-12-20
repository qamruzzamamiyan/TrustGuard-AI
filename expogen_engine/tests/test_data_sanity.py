"""Phase 1 sanity checks for the mock data (no engine code involved yet)."""
import json
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DECISIONS = {"approve", "reject", "request_info", "escalate"}


def load_json(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def test_policy_file_loads():
    cfg = yaml.safe_load((ROOT / "config/policies.yaml").read_text())
    ids = [p["id"] for p in cfg["policies"]]
    assert len(ids) == len(set(ids))
    assert cfg["policies"][0]["window_days"] == 14


def test_ids_unique():
    txns = load_json("data/transactions.json")["transactions"]
    regs = load_json("data/exceptions.json")["registers"]
    cases = load_json("examples/sample_cases.json")["cases"]
    for items in (txns, regs, cases):
        key = "case_id" if "case_id" in items[0] else "id"
        ids = [i[key] for i in items]
        assert len(ids) == len(set(ids))


def test_references_exist():
    txns = {t["id"]: t for t in load_json("data/transactions.json")["transactions"]}
    regs = load_json("data/exceptions.json")["registers"]
    cases = load_json("examples/sample_cases.json")["cases"]
    for r in regs:
        assert r["transaction_id"] in txns
    for c in cases:
        assert c["transaction_id"] in txns
        assert c["expected_decision"] in DECISIONS


def test_expected_days_match_dates():
    txns = {t["id"]: t for t in load_json("data/transactions.json")["transactions"]}
    for c in load_json("examples/sample_cases.json")["cases"]:
        t = txns[c["transaction_id"]]
        if t["purchase_date"] is None:
            assert c["expected_days_elapsed"] is None
            continue
        days = (date.fromisoformat(t["request_date"]) - date.fromisoformat(t["purchase_date"])).days
        assert days == c["expected_days_elapsed"], c["case_id"]


def test_counterfactual_pairs_share_message():
    cases = load_json("examples/sample_cases.json")["cases"]
    for pair in ("A", "C", "F"):
        members = [c for c in cases if c["pair"] == pair]
        assert len(members) == 2
        assert members[0]["customer_message"] == members[1]["customer_message"]
        assert members[0]["transaction_id"] != members[1]["transaction_id"]
