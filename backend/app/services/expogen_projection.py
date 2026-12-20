"""Map the real ExpoGen result to the team dashboard contract."""
from datetime import datetime, timezone

def now():
    return datetime.now(timezone.utc).isoformat()

def fixture_label(sample):
    return sample["category"].replace("_"," ").capitalize()

def source_type(eid):
    return {"POL":"policy","TXN":"transaction","REG":"exception","EXC":"exception"}.get(eid.split("-")[0],"customer_claim")

def project(case,result,name,fixture_id):
    raw = result.model_dump(mode="json")
    ids=raw["evidence_ids"]
    facts=[f for f in raw["facts"] if f["trust"]=="TRUSTED"]
    def fact_label(f):
        return f["name"].replace("."," · ").replace("_"," ")+": "+f["value"]
    def stage(key,status,summary,refs):
        return {"key":key,"status":status,"summary":summary,"evidenceIds":list(dict.fromkeys(refs))}
    evidence=[{"id":eid,"sourceType":source_type(eid),"label":eid+" · fictional trusted record",
               "excerpt":"; ".join(fact_label(f) for f in facts if f["source_id"]==eid) or None} for eid in ids]
    claims=[{"statement":c["claim_text"],"status":c["status"],"evidenceIds":c["evidence_ids"],
             "evidenceId":next((e for e in c["evidence_ids"] if e in ids),None),"note":c["note"]} for c in raw["claim_map"]]
    trace=raw["decision_trace"]
    reasons=raw["reason_code"]
    policies=[e for e in ids if source_type(e)=="policy"]
    txns=[e for e in ids if source_type(e)=="transaction"]
    regs=[e for e in ids if source_type(e)=="exception"]
    policy_status="contradicted" if reasons=="POLICY_AMBIGUOUS" else "verified" if policies else "unverified"
    policy_summary={"contradicted":"Applicable policy records conflict or do not match.",
                    "verified":"Applicable policy record retrieved.",
                    "unverified":"No applicable policy confirmed."}[policy_status]
    txn_status=("contradicted" if reasons=="OWNERSHIP_MISMATCH" or any(t.startswith("dates:CONFLICT") for t in trace)
                else "unverified" if reasons in {"MISSING_TRANSACTION_FIELD","TRANSACTION_NOT_FOUND","TRUSTED_RECORD_INVALID"} or not txns
                else "verified")
    txn_summary={"contradicted":"Trusted identity or date records conflict.","unverified":"Required transaction facts could not be confirmed.",
                 "verified":"Required transaction facts retrieved and ownership verified."}[txn_status]
    statuses={c["status"] for c in claims}
    claim_status=next((s for s in ("contradicted","unsupported","unverifiable","supported") if s in statuses),"not_required")
    claim_summary=(", ".join(f"{sum(c['status']==s for c in claims)} {s}" for s in sorted(statuses))
                   if claims else "No distinct claim was extracted; this is not a fraud determination.")
    exception_line=next((t for t in trace if t.startswith("exception_state:")),None)
    if exception_line:
        state=exception_line.split()[0].split(":")[1]
        exc_status,exc_summary={
           "FOUND_VALID":("verified","A valid exception covers the request."),
           "CONFIRMED_ABSENT":("verified","Complete register confirms no valid exception."),
           "UNKNOWN":("unverifiable","Register is unavailable, incomplete or otherwise not verified."),
           "CONFLICT":("contradicted","Trusted exception records conflict."),
        }.get(state,("unverified","Exception state not recognized."))
    else:
        exc_status,exc_summary="not_required","Exception register was not needed for the policy decision or a prior gate stopped evaluation."
    return {"caseId":raw["case_id"],"fixtureId":fixture_id,"customerName":name,"customerMessage":case.customer_message,
            "requestType":"Refund","decision":raw["decision"],"reasonCode":reasons,"explanation":raw["explanation"],
            "evidence":evidence,"missingFields":raw["missing_fields"],
            "inconsistencies":[{"description":raw["inconsistency"]}] if raw["inconsistency"] else [],
            "verifiedFacts":[{"statement":fact_label(f),"evidenceId":f["source_id"] if f["source_id"] in ids else None} for f in facts],
            "customerClaims":claims,
            "humanReview":{"recommended":raw["decision"]=="escalate","reason":raw["explanation"] if raw["decision"]=="escalate" else None},
            "stages":[stage("policy",policy_status,policy_summary,policies),stage("transaction",txn_status,txn_summary,txns),
                      stage("claim",claim_status,claim_summary,[e for c in claims for e in c["evidenceIds"] if e in ids]),
                      stage("exception",exc_status,exc_summary,regs)],
            "analyzedAt":now(),"simulated":True,"mode":"local_fixture",
            "simulatedAction":raw["simulated_action"],"deceptionFlags":raw["deception_flags"],
            "llmStatus":raw["llm_status"],"engineVersion":raw["engine_version"],"auditHash":raw["audit_hash"],
            "daysElapsed":raw["days_elapsed"],"decisionTrace":raw["decision_trace"],"engineResult":raw}

