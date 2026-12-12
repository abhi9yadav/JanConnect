import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base, TimestampMixin

JSONVariant = JSON().with_variant(JSONB(), "postgresql")
INR = Numeric(18, 2)


class DevelopmentProject(Base, TimestampMixin):
    __tablename__ = "development_projects"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    external_project_reference: Mapped[Optional[str]] = mapped_column(
        String(255), nullable=True, index=True
    )
    project_name: Mapped[str] = mapped_column(String(500), nullable=False, index=True)
    project_name_hi: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(64), default="OTHER", nullable=False, index=True)
    department: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    implementing_agency: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    financial_year: Mapped[Optional[str]] = mapped_column(String(16), nullable=True, index=True)
    funding_scheme: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    sanctioned_amount: Mapped[Optional[Decimal]] = mapped_column(INR, nullable=True)
    tender_value: Mapped[Optional[Decimal]] = mapped_column(INR, nullable=True)
    awarded_contract_amount: Mapped[Optional[Decimal]] = mapped_column(INR, nullable=True)
    released_amount: Mapped[Optional[Decimal]] = mapped_column(INR, nullable=True)
    actual_expenditure: Mapped[Optional[Decimal]] = mapped_column(INR, nullable=True)
    proposed_start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    official_start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    expected_completion_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    actual_completion_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    official_status: Mapped[str] = mapped_column(String(32), default="UNKNOWN", nullable=False, index=True)
    physical_progress_percent: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    provenance_label: Mapped[str] = mapped_column(
        String(32), default="OFFICIAL_SOURCE", nullable=False
    )
    verification_status: Mapped[str] = mapped_column(
        String(32), default="UNVERIFIED", nullable=False, index=True
    )
    publication_state: Mapped[str] = mapped_column(
        String(32), default="DRAFT", nullable=False, index=True
    )
    source_references: Mapped[list] = mapped_column(JSONVariant, nullable=False, default=list)


class ProjectEvent(Base, TimestampMixin):
    __tablename__ = "project_events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("development_projects.id", ondelete="CASCADE"), nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    event_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    provenance_label: Mapped[str] = mapped_column(String(32), nullable=False)
    raw_document_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("raw_documents.id", ondelete="SET NULL"), nullable=True
    )
    source_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    evidence_json: Mapped[Optional[dict]] = mapped_column(JSONVariant, nullable=True)


class ProjectLocation(Base, TimestampMixin):
    __tablename__ = "project_locations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("development_projects.id", ondelete="CASCADE"), nullable=False
    )
    entity_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("geographic_entities.id", ondelete="CASCADE"), nullable=False
    )
    certainty: Mapped[str] = mapped_column(String(32), default="VERIFIED_EXACT", nullable=False)
    raw_mention: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    __table_args__ = (UniqueConstraint("project_id", "entity_id", name="uq_proj_loc"),)


class ProjectFinancialRecord(Base, TimestampMixin):
    __tablename__ = "project_financial_records"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("development_projects.id", ondelete="CASCADE"), nullable=False
    )
    record_kind: Mapped[str] = mapped_column(String(48), nullable=False)
    amount_inr: Mapped[Decimal] = mapped_column(INR, nullable=False)
    financial_year: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    as_of_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    raw_document_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("raw_documents.id", ondelete="SET NULL"), nullable=True
    )
    source_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class ProjectSource(Base, TimestampMixin):
    __tablename__ = "project_sources"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("development_projects.id", ondelete="CASCADE"), nullable=False
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("data_sources.id", ondelete="CASCADE"), nullable=False
    )
    raw_document_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("raw_documents.id", ondelete="SET NULL"), nullable=True
    )
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class GovernmentScheme(Base, TimestampMixin):
    __tablename__ = "government_schemes"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    external_reference: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(500), nullable=False, index=True)
    name_hi: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    department: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    category: Mapped[str] = mapped_column(String(64), default="GENERAL", nullable=False, index=True)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    summary_hi: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    benefits_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    required_documents: Mapped[list] = mapped_column(JSONVariant, nullable=False, default=list)
    application_process: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    official_application_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    effective_from: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    effective_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    last_reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    publication_state: Mapped[str] = mapped_column(String(32), default="DRAFT", nullable=False, index=True)
    source_references: Mapped[list] = mapped_column(JSONVariant, nullable=False, default=list)


class SchemeEligibilityRule(Base, TimestampMixin):
    __tablename__ = "scheme_eligibility_rules"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    scheme_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("government_schemes.id", ondelete="CASCADE"), nullable=False
    )
    rule_key: Mapped[str] = mapped_column(String(128), nullable=False)
    rule_description: Mapped[str] = mapped_column(Text, nullable=False)
    rule_json: Mapped[Optional[dict]] = mapped_column(JSONVariant, nullable=True)


class SchemeLocation(Base, TimestampMixin):
    __tablename__ = "scheme_locations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    scheme_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("government_schemes.id", ondelete="CASCADE"), nullable=False
    )
    entity_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("geographic_entities.id", ondelete="CASCADE"), nullable=False
    )

    __table_args__ = (UniqueConstraint("scheme_id", "entity_id", name="uq_scheme_loc"),)


class GovernmentNotice(Base, TimestampMixin):
    __tablename__ = "government_notices"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("data_sources.id", ondelete="CASCADE"), nullable=False
    )
    raw_document_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("raw_documents.id", ondelete="SET NULL"), nullable=True
    )
    external_reference: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    notice_type: Mapped[str] = mapped_column(String(64), default="ANNOUNCEMENT", nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(600), nullable=False)
    title_hi: Mapped[Optional[str]] = mapped_column(String(600), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    department: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    published_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    expiry_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    attachment_urls: Mapped[list] = mapped_column(JSONVariant, nullable=False, default=list)
    publication_state: Mapped[str] = mapped_column(String(32), default="DRAFT", nullable=False, index=True)


class NoticeLocation(Base, TimestampMixin):
    __tablename__ = "notice_locations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    notice_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("government_notices.id", ondelete="CASCADE"), nullable=False
    )
    entity_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("geographic_entities.id", ondelete="CASCADE"), nullable=False
    )

    __table_args__ = (UniqueConstraint("notice_id", "entity_id", name="uq_notice_loc"),)


class Tender(Base, TimestampMixin):
    __tablename__ = "tenders"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("development_projects.id", ondelete="SET NULL"), nullable=True
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("data_sources.id", ondelete="CASCADE"), nullable=False
    )
    raw_document_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("raw_documents.id", ondelete="SET NULL"), nullable=True
    )
    nit_number: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(600), nullable=False)
    department: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    estimated_value_inr: Mapped[Optional[Decimal]] = mapped_column(INR, nullable=True)
    published_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    closing_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="OPEN", nullable=False)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    attachment_urls: Mapped[list] = mapped_column(JSONVariant, nullable=False, default=list)
    publication_state: Mapped[str] = mapped_column(String(32), default="DRAFT", nullable=False, index=True)


class TenderAmendment(Base, TimestampMixin):
    __tablename__ = "tender_amendments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tender_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tenders.id", ondelete="CASCADE"), nullable=False
    )
    amendment_number: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    published_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
