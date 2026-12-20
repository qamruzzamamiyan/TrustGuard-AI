from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.utils.timeutil import utcnow


class Report(Base):
    """The saved analysis result for one case (one report per case)."""

    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_pk: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), unique=True)
    decision: Mapped[str] = mapped_column(String(20))
    reason_code: Mapped[str] = mapped_column(String(100))
    explanation: Mapped[str] = mapped_column(Text)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    # JSON columns work on both SQLite and PostgreSQL.
    missing_fields: Mapped[list] = mapped_column(JSON, default=list)
    inconsistencies: Mapped[list] = mapped_column(JSON, default=list)
    verified_facts: Mapped[list] = mapped_column(JSON, default=list)
    customer_claims: Mapped[list] = mapped_column(JSON, default=list)
    human_review: Mapped[dict] = mapped_column(JSON, default=dict)
    stages: Mapped[list] = mapped_column(JSON, default=list)
    # Which adapter produced this report: "external" or "mock" (DEMO only).
    engine_mode: Mapped[str] = mapped_column(String(20), default="external")
    diagnostics: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    analyzed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    case: Mapped["Case"] = relationship(back_populates="report")
    evidence: Mapped[list["Evidence"]] = relationship(
        back_populates="report", cascade="all, delete-orphan", order_by="Evidence.position"
    )
