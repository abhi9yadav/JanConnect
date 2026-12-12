from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.civic import (
    DevelopmentProject,
    GovernmentNotice,
    NoticeLocation,
    ProjectEvent,
    ProjectFinancialRecord,
    ProjectLocation,
    ProjectSource,
    Tender,
)
from backend.app.models.ingestion import DataSource, ExtractedRecord, RawDocument
from backend.app.models.verification import DataConflict, ReviewTask
from jandata.deduplication.engine import find_matching_project
from jandata.geolocation.resolver import GeographyMentionResolver
from jandata.normalizers.civic_fields import (
    classify_project_category,
    infer_project_status_strict,
    normalize_date_flexible,
    normalize_financial_year,
)
from jandata.normalizers.money import extract_labeled_financials


@dataclass
class ProcessingSummary:
    records_processed: int = 0
    notices_created: int = 0
    tenders_created: int = 0
    projects_created: int = 0
    projects_linked: int = 0
    review_tasks_created: int = 0
    conflicts_logged: int = 0

    def to_dict(self) -> dict:
        return asdict(self)


def _parse_iso_date(val: Optional[str]) -> Optional[date]:
    if not val:
        return None
    try:
        return date.fromisoformat(val)
    except ValueError:
        return None


def _is_infrastructure_work(title: str, category: str) -> bool:
    if category != "OTHER_INFRASTRUCTURE":
        return True
    lower = title.lower()
    return any(
        kw in lower
        for kw in (
            "construction",
            "repair",
            "corridor",
            "survey",
            "boring",
            "flat",
            "निर्माण",
            "मरम्मत",
            "स्थापना",
            "कार्य",
        )
    )


def _create_review_task(
    db: Session,
    *,
    target_type: str,
    target_id,
    reason: str,
    notes: str,
    priority: int = 5,
) -> bool:
    existing = db.scalar(
        select(ReviewTask).where(
            ReviewTask.target_type == target_type,
            ReviewTask.target_id == target_id,
            ReviewTask.reason == reason,
            ReviewTask.status == "PENDING",
        )
    )
    if existing is not None:
        return False
    db.add(
        ReviewTask(
            target_type=target_type,
            target_id=target_id,
            reason=reason,
            status="PENDING",
            priority=priority,
            notes=notes,
        )
    )
    return True


def process_staged_records(
    db: Session,
    *,
    fallback_district_key: Optional[str] = "prayagraj",
    limit: int = 500,
) -> ProcessingSummary:
    """
    Transform staged Silver ExtractedRecord rows into canonical notices, tenders,
    projects, locations, financial records, and human ReviewTask items.
    """
    summary = ProcessingSummary()
    resolver = GeographyMentionResolver(db)

    staged = list(
        db.scalars(
            select(ExtractedRecord)
            .where(ExtractedRecord.publication_state.in_(["STAGED", "PENDING_REVIEW"]))
            .limit(limit)
        )
    )

    for rec in staged:
        payload = dict(rec.payload_json or {})
        title = (payload.get("title") or "").strip()
        if not title:
            continue

        desc = payload.get("description") or ""
        combined_text = f"{title}\n{desc}"
        source = db.get(DataSource, rec.source_id)
        raw_doc = db.get(RawDocument, rec.raw_document_id)
        source_url = payload.get("source_url") or (raw_doc.source_url if raw_doc else "")
        pub_date = _parse_iso_date(normalize_date_flexible(payload.get("published_date")))
        exp_date = _parse_iso_date(normalize_date_flexible(payload.get("expiry_date")))

        category = classify_project_category(combined_text)
        fy = normalize_financial_year(combined_text)
        financials = extract_labeled_financials(combined_text)
        geo_matches, geo_needs_review = resolver.resolve_text(
            combined_text, fallback_district_key=fallback_district_key
        )

        needs_review = bool(
            rec.publication_state == "PENDING_REVIEW"
            or geo_needs_review
            or financials["financial_needs_review"]
            or payload.get("requires_ocr")
            or (rec.extraction_confidence is not None and rec.extraction_confidence < 0.70)
        )

        if rec.record_type == "GOVERNMENT_NOTICE":
            existing_notice = db.scalar(
                select(GovernmentNotice).where(
                    GovernmentNotice.source_id == rec.source_id,
                    GovernmentNotice.title == title,
                    GovernmentNotice.source_url == source_url,
                )
            )
            if existing_notice is None:
                notice = GovernmentNotice(
                    source_id=rec.source_id,
                    raw_document_id=rec.raw_document_id,
                    external_reference=rec.external_reference,
                    notice_type=payload.get("notice_type") or "ANNOUNCEMENT",
                    title=title[:600],
                    description=desc or None,
                    department=payload.get("department") or (source.department if source else None),
                    published_date=pub_date,
                    expiry_date=exp_date,
                    is_archived=bool(payload.get("is_archived", False)),
                    source_url=source_url,
                    attachment_urls=payload.get("attachment_urls") or [],
                    publication_state="PENDING_REVIEW",
                )
                db.add(notice)
                db.flush()
                summary.notices_created += 1

                for gm in geo_matches:
                    db.add(NoticeLocation(notice_id=notice.id, entity_id=gm.entity_id))

                if needs_review:
                    reason = (
                        "OCR_PENDING"
                        if payload.get("requires_ocr")
                        else ("UNRESOLVED_OR_AMBIGUOUS_LOCATION" if geo_needs_review else "VERIFICATION_REQUIRED")
                    )
                    if _create_review_task(
                        db,
                        target_type="GOVERNMENT_NOTICE",
                        target_id=notice.id,
                        reason=reason,
                        notes=f"Auto-queued during Silver->Canonical processing for {title[:120]}",
                    ):
                        summary.review_tasks_created += 1

        elif rec.record_type == "TENDER":
            existing_tender = db.scalar(
                select(Tender).where(
                    Tender.source_id == rec.source_id,
                    Tender.title == title,
                    Tender.source_url == source_url,
                )
            )
            if existing_tender is None:
                dept = payload.get("department") or (source.department if source else None)
                tender_val: Optional[Decimal] = financials["tender_value_inr"]  # type: ignore[assignment]
                sanctioned_val: Optional[Decimal] = financials["sanctioned_amount_inr"]  # type: ignore[assignment]

                project_id = None
                if _is_infrastructure_work(title, category):
                    match = find_matching_project(
                        db,
                        title=title,
                        external_reference=rec.external_reference,
                        department=dept,
                    )
                    if match.match_kind in {"EXACT_REF", "HIGH_SIMILARITY"} and match.matched_project is not None:
                        project = match.matched_project
                        project_id = project.id
                        summary.projects_linked += 1
                        if tender_val is not None and project.tender_value is not None and project.tender_value != tender_val:
                            db.add(
                                DataConflict(
                                    target_type="DEVELOPMENT_PROJECT",
                                    target_id=project.id,
                                    field_name="tender_value",
                                    existing_value=str(project.tender_value),
                                    incoming_value=str(tender_val),
                                )
                            )
                            summary.conflicts_logged += 1
                            if _create_review_task(
                                db,
                                target_type="DEVELOPMENT_PROJECT",
                                target_id=project.id,
                                reason="CONFLICTING_FINANCIAL_VALUE",
                                notes=f"Conflicting tender_value {project.tender_value} vs {tender_val}",
                                priority=2,
                            ):
                                summary.review_tasks_created += 1
                    else:
                        status = infer_project_status_strict(combined_text, is_tender=True)
                        project = DevelopmentProject(
                            external_project_reference=rec.external_reference,
                            project_name=title[:500],
                            description=desc or None,
                            category=category,
                            department=dept,
                            financial_year=fy,
                            sanctioned_amount=sanctioned_val,
                            tender_value=tender_val,
                            official_status=status,
                            provenance_label="OFFICIAL_SOURCE",
                            verification_status="UNVERIFIED",
                            publication_state="PENDING_REVIEW",
                            source_references=[
                                {
                                    "source_key": source.source_key if source else None,
                                    "source_url": source_url,
                                    "raw_document_id": str(rec.raw_document_id),
                                }
                            ],
                        )
                        db.add(project)
                        db.flush()
                        project_id = project.id
                        summary.projects_created += 1

                        if match.match_kind == "CANDIDATE_REVIEW" and match.matched_project is not None:
                            if _create_review_task(
                                db,
                                target_type="DEVELOPMENT_PROJECT",
                                target_id=project.id,
                                reason="DUPLICATE_PROJECT_CANDIDATE",
                                notes=f"Similar ({match.similarity_score:.2f}) to project {match.matched_project.id}",
                                priority=3,
                            ):
                                summary.review_tasks_created += 1

                        for gm in geo_matches:
                            if db.scalar(
                                select(ProjectLocation).where(
                                    ProjectLocation.project_id == project.id,
                                    ProjectLocation.entity_id == gm.entity_id,
                                )
                            ) is None:
                                db.add(
                                    ProjectLocation(
                                        project_id=project.id,
                                        entity_id=gm.entity_id,
                                        certainty=gm.certainty,
                                        raw_mention=gm.raw_mention,
                                    )
                                )

                    # Link ProjectSource & ProjectEvent & FinancialRecord
                    db.add(
                        ProjectSource(
                            project_id=project.id,
                            source_id=rec.source_id,
                            raw_document_id=rec.raw_document_id,
                            source_url=source_url,
                        )
                    )
                    db.add(
                        ProjectEvent(
                            project_id=project.id,
                            event_type="TENDER_PUBLISHED",
                            event_date=pub_date,
                            title=title[:500],
                            description=desc or None,
                            provenance_label="OFFICIAL_SOURCE",
                            raw_document_id=rec.raw_document_id,
                            source_url=source_url,
                        )
                    )
                    if tender_val is not None:
                        db.add(
                            ProjectFinancialRecord(
                                project_id=project.id,
                                record_kind="TENDER_VALUE",
                                amount_inr=tender_val,
                                financial_year=fy,
                                as_of_date=pub_date,
                                raw_document_id=rec.raw_document_id,
                                source_url=source_url,
                            )
                        )
                    if needs_review:
                        reason = (
                            "OCR_PENDING"
                            if payload.get("requires_ocr")
                            else ("CONFLICTING_FINANCIAL_VALUE" if financials["financial_needs_review"] else "VERIFICATION_REQUIRED")
                        )
                        if _create_review_task(
                            db,
                            target_type="DEVELOPMENT_PROJECT",
                            target_id=project.id,
                            reason=reason,
                            notes=f"Review required for {title[:120]}",
                        ):
                            summary.review_tasks_created += 1

                tender = Tender(
                    project_id=project_id,
                    source_id=rec.source_id,
                    raw_document_id=rec.raw_document_id,
                    nit_number=rec.external_reference,
                    title=title[:600],
                    department=dept,
                    estimated_value_inr=tender_val,
                    published_date=pub_date,
                    closing_date=exp_date,
                    status="CLOSED" if payload.get("is_archived") else "OPEN",
                    source_url=source_url,
                    attachment_urls=payload.get("attachment_urls") or [],
                    publication_state="PENDING_REVIEW",
                )
                db.add(tender)
                db.flush()
                summary.tenders_created += 1

        rec.publication_state = "PROCESSED"
        summary.records_processed += 1

    db.flush()
    return summary
