"""Evaluation runner regression and fixture coverage."""
import pytest
from expogen_engine.evaluation import (MODES, build_case, make_client, run_one, rate,
                                       summarize, evaluate_pairs, evaluate_grid)
from expogen_engine.evaluation_cases import PAIRS

@pytest.fixture(autouse=True)
def stable_retries(monkeypatch):
    monkeypatch.setenv("EXPOGEN_LLM_MAX_RETRIES","2")
    monkeypatch.setenv("EXPOGEN_LLM_BACKOFF_SECONDS","0")

@pytest.mark.parametrize("mode",MODES)
@pytest.mark.parametrize("pair", PAIRS, ids=[p["id"] for p in PAIRS])
def test_pair_gold(pair,mode):
    for side in ("a","b"):
        case,validator=build_case(pair,side)
        row=run_one(case,validator,make_client(mode,pair[side]["fault"]),pair[side]["expected"])
        assert row["decision_correct"] and row["reason_correct"]
        assert row["missing_fields_correct"] and row["evidence_exact"] and row["evidence_membership"]
        assert row["schema_valid"]
        if mode=="offline":
            assert row["required_claims_correct"]==row["required_claims_total"]


def test_all_six_official_pairs_and_27_unique_pairs():
    assert len({p["id"] for p in PAIRS})==27
    assert {p["official_pair"] for p in PAIRS if p["official_pair"]}==set("ABCDEF")
    assert sum(p["kind"]=="counterfactual" for p in PAIRS)==24


def test_fault_fixtures_actually_exercise_retries_and_citation_guard():
    result=evaluate_pairs("offline")
    rows={r["case_id"]:r["actual"] for r in result["rows"]}
    assert rows["P22-A"]["llm_status"]=="timeout"
    assert rows["P23-A"]["llm_status"]=="ok_after_retry"
    assert rows["P23-B"]["llm_status"]=="invalid_output"
    assert "REG-777" not in rows["P24-A"]["evidence_ids"]
    assert any("unexpected_fields_dropped:evidence_ids" in n for n in rows["P24-A"]["llm_notes"])


def test_rate_zero_denominator_is_undefined():
    assert rate(0,0)=={"numerator":0,"denominator":0,"rate":None}


def test_failed_and_incorrect_rows_count_in_metrics():
    base={"decision_correct":False,"reason_correct":False,"missing_fields_correct":False,
          "evidence_exact":False,"evidence_membership":False,"schema_valid":False,
          "evidence_tp":0,"evidence_fp":0,"evidence_fn":1,"latency_ms":1.0,
          "required_claims_correct":0,"required_claims_total":0}
    rows=[{**base,"expected":{"decision":"reject"},"actual":{"decision":"approve"}},
          {**base,"expected":{"decision":"approve"},"actual":{"decision":"reject"}},
          {**base,"expected":{"decision":"request_info"},"actual":{}}]
    s=summarize(rows)
    assert s["false_approval_rate"]==rate(1,2)
    assert s["false_rejection_rate"]==rate(1,1)
    assert s["decision_accuracy"]==rate(0,3)
    assert s["uncertainty_accuracy"]==rate(0,1)
    assert s["confusion_matrix"]["request_info"]["invalid"]==1
    assert s["evidence_recall"]==rate(0,3)


def test_generated_grid_size_and_gold():
    grid=evaluate_grid()["summary"]
    assert grid["decision_accuracy"]==rate(90,90)
    assert grid["evidence_exact"]==rate(90,90)
