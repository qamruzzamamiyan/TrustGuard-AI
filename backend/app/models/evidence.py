from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Evidence(Base):
    """One evidence item cited by a report (stages/facts/claims point at evidence_id)."""

    __tablename__ = "evidence"
    __table_args__ = (UniqueConstraint("report_pk", "evidence_id", name="uq_evidence_per_report"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_pk: Mapped[int] = mapped_column(ForeignKey("reports.id", ondelete="CASCADE"), index=True)
    evidence_id: Mapped[str] = mapped_column(String(100))  # e.g. "EVID-001"
    source_type: Mapped[str] = mapped_column(String(20))
    label: Mapped[str] = mapped_column(String(300))
    excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    position: Mapped[int] = mapped_column(Integer, default=0)

    report: Mapped["Report"] = relationship(back_populates="evidence")
