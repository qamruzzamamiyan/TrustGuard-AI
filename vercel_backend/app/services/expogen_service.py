"""In-process ExpoGen integration using only server-owned fictional records."""
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from app.core.exceptions import ConflictError, DatabaseError, NotFoundError, ValidationAppError, AIEngineBadResponseError
from app.models import Case
from app.schemas.common import AIEngineHealth
from app.schemas.report import AnalysisContent
from app.services import report_service
from app.services.expogen_projection import project, fixture_label
from expogen_engine import MockValidator, evaluate
from expogen_engine.gemini_client import GeminiClient, selected_provider, gemini_model
import os
from expogen_engine.mock_validator import load_sample_cases

FIXTURES = {case.case_id: (case, sample) for case, sample in load_sample_cases()}
DIAGNOSTIC_KEYS = ("customerMessage", "fixtureId", "mode", "simulated", "simulatedAction",
                   "deceptionFlags", "llmStatus", "engineVersion", "auditHash", "daysElapsed",
                   "decisionTrace", "engineResult", "llmProvider", "llmModel")


class FixtureEngine:
    mode = "local_fixture"

    async def analyze(self, request):
        raise ValidationAppError("Use the approved source-bundle upload route; arbitrary evidence is not trusted.")

    async def health(self):
        provider = selected_provider()
        message = "Offline claim extraction; fictional records; simulation only."
        if provider == "gemini":
            message = ("Gemini configured (live availability unverified)" if os.getenv("GEMINI_API_KEY")
                       else "Gemini key missing; offline fallback")
        return AIEngineHealth(mode=self.mode, status="ok", message=message)


def list_fixtures():
    return {"fixtures": [
        {"id": fid, "label": fixture_label(sample), "customerName": f"Demo {case.authenticated_customer_id}",
         "customerMessage": case.customer_message, "transactionId": case.transaction_id}
        for fid, (case, sample) in FIXTURES.items()
    ]}


def _create(db, cid, fid, name, message, live=False):
    template, _ = FIXTURES[fid]
    engine_case = template.model_copy(update={"case_id": cid, "customer_message": message})
    use_gemini = live and selected_provider() == "gemini"
    client = GeminiClient() if use_gemini else None
    raw = evaluate(engine_case, MockValidator(), llm_client=client)
    projected = project(engine_case, raw, name, fid)
    projected["decision"] = projected["decision"].upper()
    projected["llmProvider"] = "gemini" if use_gemini else "none"
    projected["llmModel"] = gemini_model() if use_gemini else None
    content = AnalysisContent.model_validate(projected)
    if content.dangling_references():
        raise AIEngineBadResponseError("ExpoGen returned dangling evidence references.")
    case = Case(case_id=cid, customer_name=name, request_type="Refund",
                customer_message=message, status="PENDING")
    db.add(case)
    diagnostics = {key: projected[key] for key in DIAGNOSTIC_KEYS}
    report = report_service.save_report(db, case, content, engine_mode="local_fixture", diagnostics=diagnostics)
    return case, report


def seed(db):
    """Seed fictional demo history once; never overwrite persisted reports."""
    known = set(db.scalars(select(Case.case_id)).all())
    for fid, (case, _) in FIXTURES.items():
        if fid not in known:
            _create(db, fid, fid, f"Demo {case.authenticated_customer_id}", case.customer_message)
    db.commit()


def analyze_fixture(db, draft):
    fid, cid = draft.fixtureId, draft.caseId
    if fid not in FIXTURES:
        raise NotFoundError("Unknown fictional fixture.")
    if draft.requestType != "Refund":
        raise ValidationAppError("ExpoGen currently evaluates refunds only.")
    if cid in FIXTURES:
        raise ConflictError("Use a new case ID; built-in fixtures cannot be overwritten.")
    prior = db.scalar(select(Case).where(Case.case_id == cid))
    if prior:
        if (prior.report and prior.report.engine_mode == "local_fixture"
                and (prior.report.diagnostics or {}).get("fixtureId") == fid
                and prior.customer_name == draft.customerName and prior.customer_message == draft.customerMessage):
            return report_service.to_response(prior, prior.report)
        raise ConflictError("Case ID already exists. Generate a new case ID.")
    try:
        case, report = _create(db, cid, fid, draft.customerName, draft.customerMessage, live=True)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ConflictError("Case ID already exists. Generate a new case ID.") from None
    except SQLAlchemyError:
        db.rollback()
        raise DatabaseError() from None
    return report_service.to_response(case, report)
