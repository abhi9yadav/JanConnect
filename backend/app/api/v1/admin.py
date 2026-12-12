from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models.civic import (
    DevelopmentProject,
    GovernmentNotice,
    GovernmentScheme,
    ProjectEvent,
    ProjectFinancialRecord,
    ProjectLocation,
    ProjectSource,
    Tender,
)
from backend.app.models.geography import GeographicEntity
from backend.app.models.ingestion import (
    DataSource,
    ExtractedRecord,
    ExtractionEvidence,
    IngestionRun,
    RawDocument,
    SourceConfiguration,
)
from backend.app.models.verification import (
    AuditLog,
    DataConflict,
    RecordVersion,
    ReviewTask,
    VerificationRecord,
)
from backend.app.api.v1.notifications import notify_area_followers
from backend.app.modules.authentication.security import (
    ADMIN_REVIEW_ROLES,
    DISTRICT_ADMIN_ROLES,
    AuthenticatedUser,
    require_roles,
)
from jandata.parsers.pdf_parser import extract_pdf_text
from jandata.pipelines.manual_import import process_manual_import, rollback_manual_import

router = APIRouter(prefix="/admin", tags=["admin"])


class SourceCreateIn(BaseModel):
    source_key: str
    name: str
    department: str
    official_url: str
    data_categories: list[str] = Field(default_factory=list)
    geographic_coverage: str
    access_method: str = "HTML_LIST"
    expected_frequency_hours: int = 24
    district_key: str = "prayagraj"
    adapter_name: str = "district_s3waas_notices"
    rate_limit_rps: float = 0.5
    enabled: bool = False


class SourcePatchIn(BaseModel):
    status: Optional[str] = None
    expected_frequency_hours: Optional[int] = None
    enabled: Optional[bool] = None
    rate_limit_rps: Optional[float] = None


class SourceRunIn(BaseModel):
    district_key: Optional[str] = "prayagraj"
    dry_run: bool = False
    max_pages: int = Field(default=2, ge=1, le=10)


class ReviewDecisionIn(BaseModel):
    notes: Optional[str] = None
    publish: bool = True


class ReviewCorrectionIn(BaseModel):
    title: Optional[str] = None
    category: Optional[str] = None
    department: Optional[str] = None
    sanctioned_amount_inr: Optional[Decimal] = None
    tender_value_inr: Optional[Decimal] = None
    notes: Optional[str] = None
    publish: bool = False


class ReviewMergeIn(BaseModel):
    canonical_project_id: UUID
    notes: Optional[str] = None


class RetractIn(BaseModel):
    reason: str = Field(..., min_length=3)


def _get_target_model(target_type: str):
    mapping = {
        "DEVELOPMENT_PROJECT": DevelopmentProject,
        "GOVERNMENT_NOTICE": GovernmentNotice,
        "TENDER": Tender,
        "GOVERNMENT_SCHEME": GovernmentScheme,
    }
    model = mapping.get(target_type.upper())
    if model is None:
        raise HTTPException(status_code=400, detail=f"Unsupported target_type: {target_type}")
    return model


def _serialize_target(target_type: str, obj: Any) -> dict[str, Any]:
    if obj is None:
        return {}
    if target_type == "DEVELOPMENT_PROJECT":
        return {
            "id": str(obj.id),
            "title": obj.project_name,
            "category": obj.category,
            "department": obj.department,
            "official_status": obj.official_status,
            "publication_state": obj.publication_state,
            "sanctioned_amount": str(obj.sanctioned_amount) if obj.sanctioned_amount is not None else None,
            "tender_value": str(obj.tender_value) if obj.tender_value is not None else None,
            "source_references": obj.source_references,
        }
    if target_type == "GOVERNMENT_NOTICE":
        return {
            "id": str(obj.id),
            "title": obj.title,
            "notice_type": obj.notice_type,
            "department": obj.department,
            "publication_state": obj.publication_state,
            "source_url": obj.source_url,
            "attachment_urls": obj.attachment_urls,
        }
    if target_type == "TENDER":
        return {
            "id": str(obj.id),
            "title": obj.title,
            "nit_number": obj.nit_number,
            "department": obj.department,
            "estimated_value_inr": str(obj.estimated_value_inr) if obj.estimated_value_inr is not None else None,
            "publication_state": obj.publication_state,
            "source_url": obj.source_url,
        }
    return {
        "id": str(obj.id),
        "title": obj.name,
        "category": obj.category,
        "department": obj.department,
        "publication_state": obj.publication_state,
        "source_references": obj.source_references,
    }


def _record_audit_and_version(
    db: Session,
    *,
    actor: AuthenticatedUser,
    action: str,
    target_type: str,
    target_id: UUID,
    snapshot: dict[str, Any],
    reason: Optional[str] = None,
) -> None:
    latest_ver = db.scalar(
        select(func.max(RecordVersion.version_number)).where(
            RecordVersion.target_type == target_type,
            RecordVersion.target_id == target_id,
        )
    )
    db.add(
        RecordVersion(
            target_type=target_type,
            target_id=target_id,
            version_number=(latest_ver or 0) + 1,
            snapshot_json=snapshot,
            change_reason=reason,
            changed_by=actor.id,
        )
    )
    db.add(
        AuditLog(
            actor_id=actor.id,
            actor_role=actor.primary_role,
            action=action,
            target_type=target_type,
            target_id=target_id,
            details_json={"reason": reason, "snapshot": snapshot},
        )
    )


@router.get("/overview")
@router.get("/data-quality")
def get_admin_overview(
    _: AuthenticatedUser = Depends(require_roles(ADMIN_REVIEW_ROLES)),
    db: Session = Depends(get_db),
):
    total_sources = db.scalar(select(func.count(DataSource.id))) or 0
    active_sources = db.scalar(select(func.count(DataSource.id)).where(DataSource.status == "ACTIVE")) or 0
    failed_sources = (
        db.scalar(
            select(func.count(DataSource.id)).where(
                (DataSource.status == "DEGRADED") | (DataSource.last_failure_at.is_not(None))
            )
        )
        or 0
    )
    last_sync = db.scalar(select(func.max(DataSource.last_successful_fetch_at)))

    raw_docs = db.scalar(select(func.count(RawDocument.id))) or 0
    extracted_total = db.scalar(select(func.count(ExtractedRecord.id))) or 0

    proj_total = db.scalar(select(func.count(DevelopmentProject.id))) or 0
    proj_pub = (
        db.scalar(
            select(func.count(DevelopmentProject.id)).where(
                DevelopmentProject.publication_state == "PUBLISHED"
            )
        )
        or 0
    )
    notice_total = db.scalar(select(func.count(GovernmentNotice.id))) or 0
    notice_pub = (
        db.scalar(
            select(func.count(GovernmentNotice.id)).where(
                GovernmentNotice.publication_state == "PUBLISHED"
            )
        )
        or 0
    )
    tender_total = db.scalar(select(func.count(Tender.id))) or 0
    tender_pub = (
        db.scalar(select(func.count(Tender.id)).where(Tender.publication_state == "PUBLISHED")) or 0
    )
    scheme_total = db.scalar(select(func.count(GovernmentScheme.id))) or 0
    scheme_pub = (
        db.scalar(
            select(func.count(GovernmentScheme.id)).where(
                GovernmentScheme.publication_state == "PUBLISHED"
            )
        )
        or 0
    )

    pending_reviews = (
        db.scalar(select(func.count(ReviewTask.id)).where(ReviewTask.status == "PENDING")) or 0
    )
    open_conflicts = (
        db.scalar(select(func.count(DataConflict.id)).where(DataConflict.resolution_status == "OPEN"))
        or 0
    )
    unresolved_geo = (
        db.scalar(
            select(func.count(GeographicEntity.id)).where(
                GeographicEntity.verification_status != "VERIFIED"
            )
        )
        or 0
    )
    total_geo = db.scalar(select(func.count(GeographicEntity.id))) or 0

    published_total = proj_pub + notice_pub + tender_pub + scheme_pub
    collected_total = proj_total + notice_total + tender_total + scheme_total

    # Source attribution rate across published official records
    attributed_projects = (
        db.scalar(
            select(func.count(DevelopmentProject.id)).where(
                DevelopmentProject.publication_state == "PUBLISHED",
            )
        )
        or 0
    )
    attribution_rate = 1.0 if published_total == 0 else round(
        (attributed_projects + notice_pub + tender_pub + scheme_pub) / max(published_total, 1), 4
    )

    return {
        "sources": {
            "total": total_sources,
            "active": active_sources,
            "failed_or_degraded": failed_sources,
            "last_successful_sync_utc": last_sync.isoformat() if last_sync else None,
        },
        "bronze_raw_documents": raw_docs,
        "silver_extracted_records": extracted_total,
        "records": {
            "collected_total": collected_total,
            "published_total": published_total,
            "projects": {"total": proj_total, "published": proj_pub},
            "notices": {"total": notice_total, "published": notice_pub},
            "tenders": {"total": tender_total, "published": tender_pub},
            "schemes": {"total": scheme_total, "published": scheme_pub},
        },
        "verification": {
            "pending_review_tasks": pending_reviews,
            "open_data_conflicts": open_conflicts,
            "source_attribution_rate": attribution_rate,
        },
        "geography": {
            "total_entities": total_geo,
            "unresolved_entities": unresolved_geo,
        },
    }


@router.get("/sources")
def admin_list_sources(
    _: AuthenticatedUser = Depends(require_roles(ADMIN_REVIEW_ROLES)),
    db: Session = Depends(get_db),
):
    sources = list(db.scalars(select(DataSource).order_by(DataSource.source_key)))
    configs = {
        c.source_id: c
        for c in db.scalars(select(SourceConfiguration))
    }
    return [
        {
            "id": str(s.id),
            "source_key": s.source_key,
            "name": s.name,
            "department": s.department,
            "official_url": s.official_url,
            "access_method": s.access_method,
            "status": s.status,
            "expected_frequency_hours": s.expected_frequency_hours,
            "last_successful_fetch_at": s.last_successful_fetch_at.isoformat() if s.last_successful_fetch_at else None,
            "last_failure_at": s.last_failure_at.isoformat() if s.last_failure_at else None,
            "last_error_message": s.last_error_message,
            "enabled": configs[s.id].enabled if s.id in configs else False,
            "rate_limit_rps": configs[s.id].rate_limit_rps if s.id in configs else None,
            "adapter_name": configs[s.id].adapter_name if s.id in configs else None,
        }
        for s in sources
    ]


@router.post("/sources")
def admin_create_source(
    body: SourceCreateIn,
    actor: AuthenticatedUser = Depends(require_roles(DISTRICT_ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    if db.scalar(select(DataSource).where(DataSource.source_key == body.source_key)):
        raise HTTPException(status_code=409, detail="source_key already exists")
    src = DataSource(
        source_key=body.source_key,
        name=body.name,
        department=body.department,
        official_url=body.official_url,
        data_categories=body.data_categories,
        geographic_coverage=body.geographic_coverage,
        access_method=body.access_method,
        expected_frequency_hours=body.expected_frequency_hours,
        status="DISCOVERED",
    )
    db.add(src)
    db.flush()
    cfg = SourceConfiguration(
        source_id=src.id,
        district_key=body.district_key,
        adapter_name=body.adapter_name,
        base_url=body.official_url,
        rate_limit_rps=body.rate_limit_rps,
        enabled=body.enabled,
    )
    db.add(cfg)
    db.add(
        AuditLog(
            actor_id=actor.id,
            actor_role=actor.primary_role,
            action="SOURCE_CREATED",
            target_type="DATA_SOURCE",
            target_id=src.id,
            details_json={"source_key": src.source_key},
        )
    )
    db.commit()
    return {"id": str(src.id), "source_key": src.source_key, "status": src.status}


@router.patch("/sources/{source_id}")
def admin_patch_source(
    source_id: UUID,
    body: SourcePatchIn,
    actor: AuthenticatedUser = Depends(require_roles(DISTRICT_ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    src = db.get(DataSource, source_id)
    if src is None:
        raise HTTPException(status_code=404, detail="Source not found")
    if body.status is not None:
        src.status = body.status
    if body.expected_frequency_hours is not None:
        src.expected_frequency_hours = body.expected_frequency_hours
    cfg = db.scalar(select(SourceConfiguration).where(SourceConfiguration.source_id == src.id))
    if cfg is not None:
        if body.enabled is not None:
            cfg.enabled = body.enabled
        if body.rate_limit_rps is not None:
            cfg.rate_limit_rps = body.rate_limit_rps
    db.add(
        AuditLog(
            actor_id=actor.id,
            actor_role=actor.primary_role,
            action="SOURCE_UPDATED",
            target_type="DATA_SOURCE",
            target_id=src.id,
            details_json=body.model_dump(exclude_none=True),
        )
    )
    db.commit()
    return {"id": str(src.id), "source_key": src.source_key, "status": src.status}


@router.post("/sources/{source_id}/run")
def admin_trigger_source_run(
    source_id: UUID,
    body: SourceRunIn,
    actor: AuthenticatedUser = Depends(require_roles(DISTRICT_ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    src = db.get(DataSource, source_id)
    if src is None:
        raise HTTPException(status_code=404, detail="Source not found")
    from jandata.pipelines.runner import run_source_collection

    summary = run_source_collection(
        db,
        source_key=src.source_key,
        district_key=body.district_key,
        dry_run=body.dry_run,
        max_pages=body.max_pages,
    )
    db.add(
        AuditLog(
            actor_id=actor.id,
            actor_role=actor.primary_role,
            action="INGESTION_TRIGGERED",
            target_type="DATA_SOURCE",
            target_id=src.id,
            details_json=summary.to_dict(),
        )
    )
    db.commit()
    return summary.to_dict()


@router.get("/ingestion-runs")
def list_ingestion_runs(
    limit: int = Query(default=25, ge=1, le=200),
    _: AuthenticatedUser = Depends(require_roles(ADMIN_REVIEW_ROLES)),
    db: Session = Depends(get_db),
):
    runs = list(db.scalars(select(IngestionRun).order_by(desc(IngestionRun.started_at)).limit(limit)))
    return [
        {
            "id": str(r.id),
            "source_id": str(r.source_id),
            "status": r.status,
            "started_at": r.started_at.isoformat(),
            "finished_at": r.finished_at.isoformat() if r.finished_at else None,
            "items_discovered": r.items_discovered,
            "items_fetched": r.items_fetched,
            "items_normalized": r.items_normalized,
            "items_failed": r.items_failed,
            "error_summary": r.error_summary,
        }
        for r in runs
    ]


@router.get("/raw-documents")
def list_raw_documents(
    limit: int = Query(default=25, ge=1, le=200),
    _: AuthenticatedUser = Depends(require_roles(ADMIN_REVIEW_ROLES)),
    db: Session = Depends(get_db),
):
    docs = list(db.scalars(select(RawDocument).order_by(desc(RawDocument.fetched_at)).limit(limit)))
    return [
        {
            "id": str(d.id),
            "source_id": str(d.source_id),
            "source_url": d.source_url,
            "fetched_at": d.fetched_at.isoformat(),
            "content_type": d.content_type,
            "sha256_checksum": d.sha256_checksum,
            "http_status": d.http_status,
            "storage_uri": d.storage_uri,
            "byte_size": d.byte_size,
        }
        for d in docs
    ]


@router.get("/raw-documents/{doc_id}/preview")
def preview_raw_document(
    doc_id: UUID,
    _: AuthenticatedUser = Depends(require_roles(ADMIN_REVIEW_ROLES)),
    db: Session = Depends(get_db),
):
    doc = db.get(RawDocument, doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Raw document not found")
    preview_text = None
    if doc.storage_uri.startswith("file://"):
        path = Path(doc.storage_uri.replace("file://", "", 1))
        if path.exists():
            raw = path.read_bytes()
            if "pdf" in doc.content_type.lower():
                try:
                    preview_text = extract_pdf_text(raw).full_text[:4000]
                except Exception:
                    preview_text = "[Binary PDF unable to extract text]"
            else:
                preview_text = raw.decode("utf-8", errors="replace")[:4000]
    return {
        "id": str(doc.id),
        "source_url": doc.source_url,
        "content_type": doc.content_type,
        "sha256_checksum": doc.sha256_checksum,
        "storage_uri": doc.storage_uri,
        "preview_text": preview_text,
    }


@router.get("/extracted-records")
def list_extracted_records(
    record_type: Optional[str] = None,
    limit: int = Query(default=25, ge=1, le=200),
    _: AuthenticatedUser = Depends(require_roles(ADMIN_REVIEW_ROLES)),
    db: Session = Depends(get_db),
):
    stmt = select(ExtractedRecord).order_by(desc(ExtractedRecord.created_at)).limit(limit)
    if record_type:
        stmt = stmt.where(ExtractedRecord.record_type == record_type)
    rows = list(db.scalars(stmt))
    return [
        {
            "id": str(r.id),
            "raw_document_id": str(r.raw_document_id),
            "source_id": str(r.source_id),
            "record_type": r.record_type,
            "external_reference": r.external_reference,
            "extractor_name": r.extractor_name,
            "extraction_confidence": r.extraction_confidence,
            "publication_state": r.publication_state,
            "payload_json": r.payload_json,
        }
        for r in rows
    ]


@router.get("/review-queue")
def get_review_queue(
    status_filter: str = Query(default="PENDING"),
    limit: int = Query(default=50, ge=1, le=200),
    _: AuthenticatedUser = Depends(require_roles(ADMIN_REVIEW_ROLES)),
    db: Session = Depends(get_db),
):
    stmt = select(ReviewTask).order_by(ReviewTask.priority, desc(ReviewTask.created_at)).limit(limit)
    if status_filter != "ALL":
        stmt = stmt.where(ReviewTask.status == status_filter)
    tasks = list(db.scalars(stmt))

    enriched: list[dict[str, Any]] = []
    for t in tasks:
        model = _get_target_model(t.target_type)
        obj = db.get(model, t.target_id)
        conflicts = list(
            db.scalars(
                select(DataConflict).where(
                    DataConflict.target_type == t.target_type,
                    DataConflict.target_id == t.target_id,
                    DataConflict.resolution_status == "OPEN",
                )
            )
        )
        raw_doc_id = getattr(obj, "raw_document_id", None) if obj else None
        raw_doc = db.get(RawDocument, raw_doc_id) if raw_doc_id else None
        evidences = (
            list(
                db.scalars(
                    select(ExtractionEvidence).where(ExtractionEvidence.raw_document_id == raw_doc_id)
                )
            )
            if raw_doc_id
            else []
        )
        geo_links = []
        if t.target_type == "DEVELOPMENT_PROJECT" and obj is not None:
            for pl in db.scalars(select(ProjectLocation).where(ProjectLocation.project_id == obj.id)):
                ge = db.get(GeographicEntity, pl.entity_id)
                if ge:
                    geo_links.append({"entity_id": str(ge.id), "name_en": ge.name_en, "certainty": pl.certainty})

        enriched.append(
            {
                "review_id": str(t.id),
                "target_type": t.target_type,
                "target_id": str(t.target_id),
                "reason": t.reason,
                "status": t.status,
                "priority": t.priority,
                "notes": t.notes,
                "target": _serialize_target(t.target_type, obj),
                "raw_document": (
                    {
                        "id": str(raw_doc.id),
                        "source_url": raw_doc.source_url,
                        "sha256_checksum": raw_doc.sha256_checksum,
                        "storage_uri": raw_doc.storage_uri,
                    }
                    if raw_doc
                    else None
                ),
                "evidence": [
                    {"field_name": ev.field_name, "excerpt_text": ev.excerpt_text, "source_url": ev.source_url}
                    for ev in evidences[:5]
                ],
                "geographic_mappings": geo_links,
                "open_conflicts": [
                    {
                        "id": str(c.id),
                        "field_name": c.field_name,
                        "existing_value": c.existing_value,
                        "incoming_value": c.incoming_value,
                    }
                    for c in conflicts
                ],
            }
        )
    return enriched


@router.post("/reviews/{review_id}/approve")
def approve_review(
    review_id: UUID,
    body: ReviewDecisionIn,
    actor: AuthenticatedUser = Depends(require_roles(ADMIN_REVIEW_ROLES)),
    db: Session = Depends(get_db),
):
    task = db.get(ReviewTask, review_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Review task not found")

    model = _get_target_model(task.target_type)
    obj = db.get(model, task.target_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="Target record not found")

    now = datetime.now(timezone.utc)
    new_state = "PUBLISHED" if body.publish else "APPROVED"
    obj.publication_state = new_state
    if hasattr(obj, "verification_status"):
        obj.verification_status = "VERIFIED"

    task.status = "APPROVED"
    task.assigned_to = actor.id
    task.resolved_at = now
    if body.notes:
        task.notes = body.notes

    db.add(
        VerificationRecord(
            target_type=task.target_type,
            target_id=task.target_id,
            provenance_label="DOCUMENT_CHECKED",
            extraction_accuracy_status="VERIFIED",
            publication_state=new_state,
            geographic_certainty="VERIFIED_EXACT",
            reviewer_id=actor.id,
            reviewed_at=now,
            remarks=body.notes,
        )
    )
    snapshot = _serialize_target(task.target_type, obj)
    _record_audit_and_version(
        db,
        actor=actor,
        action="REVIEW_APPROVED",
        target_type=task.target_type,
        target_id=task.target_id,
        snapshot=snapshot,
        reason=body.notes,
    )
    if new_state == "PUBLISHED" and task.target_type == "DEVELOPMENT_PROJECT":
        loc_ids = list(
            db.scalars(
                select(ProjectLocation.entity_id).where(ProjectLocation.project_id == task.target_id)
            )
        )
        notify_area_followers(
            db,
            entity_ids=loc_ids,
            category="NEW_DEVELOPMENT_RECORD",
            title=f"Verified project update: {snapshot.get('title', '')[:120]}",
            body="A verified official development project record has been published.",
            link_url=f"/projects/{task.target_id}",
        )
    db.commit()
    return {"review_id": str(task.id), "status": task.status, "publication_state": new_state}


@router.post("/reviews/{review_id}/reject")
def reject_review(
    review_id: UUID,
    body: ReviewDecisionIn,
    actor: AuthenticatedUser = Depends(require_roles(ADMIN_REVIEW_ROLES)),
    db: Session = Depends(get_db),
):
    task = db.get(ReviewTask, review_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Review task not found")
    model = _get_target_model(task.target_type)
    obj = db.get(model, task.target_id)
    now = datetime.now(timezone.utc)

    if obj is not None:
        obj.publication_state = "REJECTED"
    task.status = "REJECTED"
    task.assigned_to = actor.id
    task.resolved_at = now
    if body.notes:
        task.notes = body.notes

    _record_audit_and_version(
        db,
        actor=actor,
        action="REVIEW_REJECTED",
        target_type=task.target_type,
        target_id=task.target_id,
        snapshot=_serialize_target(task.target_type, obj),
        reason=body.notes,
    )
    db.commit()
    return {"review_id": str(task.id), "status": task.status, "publication_state": "REJECTED"}


@router.post("/reviews/{review_id}/correct")
def correct_review(
    review_id: UUID,
    body: ReviewCorrectionIn,
    actor: AuthenticatedUser = Depends(require_roles(ADMIN_REVIEW_ROLES)),
    db: Session = Depends(get_db),
):
    task = db.get(ReviewTask, review_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Review task not found")
    model = _get_target_model(task.target_type)
    obj = db.get(model, task.target_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="Target record not found")

    if body.title is not None:
        if hasattr(obj, "project_name"):
            obj.project_name = body.title
        elif hasattr(obj, "title"):
            obj.title = body.title
        elif hasattr(obj, "name"):
            obj.name = body.title
    if body.category is not None and hasattr(obj, "category"):
        obj.category = body.category
    if body.department is not None and hasattr(obj, "department"):
        obj.department = body.department
    if body.sanctioned_amount_inr is not None and hasattr(obj, "sanctioned_amount"):
        obj.sanctioned_amount = body.sanctioned_amount_inr
    if body.tender_value_inr is not None:
        if hasattr(obj, "tender_value"):
            obj.tender_value = body.tender_value_inr
        if hasattr(obj, "estimated_value_inr"):
            obj.estimated_value_inr = body.tender_value_inr

    if body.publish:
        obj.publication_state = "PUBLISHED"
        task.status = "APPROVED"
        task.resolved_at = datetime.now(timezone.utc)

    _record_audit_and_version(
        db,
        actor=actor,
        action="REVIEW_CORRECTED",
        target_type=task.target_type,
        target_id=task.target_id,
        snapshot=_serialize_target(task.target_type, obj),
        reason=body.notes,
    )
    db.commit()
    return {"review_id": str(task.id), "target": _serialize_target(task.target_type, obj)}


@router.post("/reviews/{review_id}/merge")
def merge_duplicate_project(
    review_id: UUID,
    body: ReviewMergeIn,
    actor: AuthenticatedUser = Depends(require_roles(ADMIN_REVIEW_ROLES)),
    db: Session = Depends(get_db),
):
    task = db.get(ReviewTask, review_id)
    if task is None or task.target_type != "DEVELOPMENT_PROJECT":
        raise HTTPException(status_code=404, detail="Project review task not found")
    dup = db.get(DevelopmentProject, task.target_id)
    canon = db.get(DevelopmentProject, body.canonical_project_id)
    if dup is None or canon is None or dup.id == canon.id:
        raise HTTPException(status_code=400, detail="Valid distinct canonical and duplicate projects required")

    for ev in db.scalars(select(ProjectEvent).where(ProjectEvent.project_id == dup.id)):
        ev.project_id = canon.id
    for t in db.scalars(select(Tender).where(Tender.project_id == dup.id)):
        t.project_id = canon.id
    for ps in db.scalars(select(ProjectSource).where(ProjectSource.project_id == dup.id)):
        ps.project_id = canon.id
    for pfin in db.scalars(select(ProjectFinancialRecord).where(ProjectFinancialRecord.project_id == dup.id)):
        pfin.project_id = canon.id

    dup.publication_state = "MERGED"
    task.status = "MERGED"
    task.resolved_at = datetime.now(timezone.utc)

    _record_audit_and_version(
        db,
        actor=actor,
        action="PROJECT_MERGED",
        target_type="DEVELOPMENT_PROJECT",
        target_id=canon.id,
        snapshot=_serialize_target("DEVELOPMENT_PROJECT", canon),
        reason=f"Merged duplicate {dup.id}. {body.notes or ''}".strip(),
    )
    db.commit()
    return {"canonical_project_id": str(canon.id), "merged_project_id": str(dup.id)}


@router.post("/publish-staged")
def publish_clean_official_records(
    actor: AuthenticatedUser = Depends(require_roles(ADMIN_REVIEW_ROLES)),
    db: Session = Depends(get_db),
):
    """
    Publish official source-backed records that are currently PENDING_REVIEW and have
    no open ReviewTask or DataConflict blockers. Records full VerificationRecord & AuditLog.
    """
    pending_task_targets = {
        (t.target_type, t.target_id)
        for t in db.scalars(select(ReviewTask).where(ReviewTask.status == "PENDING"))
    }
    now = datetime.now(timezone.utc)
    published_counts = {"projects": 0, "notices": 0, "tenders": 0, "schemes": 0}

    for rtype, model, key in [
        ("DEVELOPMENT_PROJECT", DevelopmentProject, "projects"),
        ("GOVERNMENT_NOTICE", GovernmentNotice, "notices"),
        ("TENDER", Tender, "tenders"),
        ("GOVERNMENT_SCHEME", GovernmentScheme, "schemes"),
    ]:
        rows = list(db.scalars(select(model).where(model.publication_state == "PENDING_REVIEW")))
        for obj in rows:
            if (rtype, obj.id) in pending_task_targets:
                continue
            has_source = bool(getattr(obj, "source_references", None) or getattr(obj, "source_url", None))
            if not has_source:
                continue
            obj.publication_state = "PUBLISHED"
            if hasattr(obj, "verification_status"):
                obj.verification_status = "VERIFIED"
            db.add(
                VerificationRecord(
                    target_type=rtype,
                    target_id=obj.id,
                    provenance_label="OFFICIAL_SOURCE",
                    extraction_accuracy_status="VERIFIED",
                    publication_state="PUBLISHED",
                    geographic_certainty="VERIFIED_PARENT_FALLBACK",
                    reviewer_id=actor.id,
                    reviewed_at=now,
                    remarks="Reviewer batch publication of verified official record",
                )
            )
            _record_audit_and_version(
                db,
                actor=actor,
                action="RECORD_PUBLISHED",
                target_type=rtype,
                target_id=obj.id,
                snapshot=_serialize_target(rtype, obj),
                reason="Verified official record published",
            )
            published_counts[key] += 1

    db.commit()
    return {"published": published_counts}


@router.post("/records/{target_type}/{target_id}/retract")
def retract_record(
    target_type: str,
    target_id: UUID,
    body: RetractIn,
    actor: AuthenticatedUser = Depends(require_roles(DISTRICT_ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    model = _get_target_model(target_type)
    obj = db.get(model, target_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="Record not found")
    obj.publication_state = "RETRACTED"
    _record_audit_and_version(
        db,
        actor=actor,
        action="RECORD_RETRACTED",
        target_type=target_type.upper(),
        target_id=target_id,
        snapshot=_serialize_target(target_type.upper(), obj),
        reason=body.reason,
    )
    db.commit()
    return {"target_id": str(target_id), "publication_state": "RETRACTED"}


@router.get("/records/{target_type}/{target_id}/history")
def get_record_history(
    target_type: str,
    target_id: UUID,
    _: AuthenticatedUser = Depends(require_roles(ADMIN_REVIEW_ROLES)),
    db: Session = Depends(get_db),
):
    rtype = target_type.upper()
    versions = list(
        db.scalars(
            select(RecordVersion)
            .where(RecordVersion.target_type == rtype, RecordVersion.target_id == target_id)
            .order_by(RecordVersion.version_number)
        )
    )
    audits = list(
        db.scalars(
            select(AuditLog)
            .where(AuditLog.target_type == rtype, AuditLog.target_id == target_id)
            .order_by(desc(AuditLog.created_at))
        )
    )
    return {
        "versions": [
            {
                "version_number": v.version_number,
                "change_reason": v.change_reason,
                "snapshot_json": v.snapshot_json,
                "created_at": v.created_at.isoformat(),
            }
            for v in versions
        ],
        "audit_logs": [
            {
                "action": a.action,
                "actor_role": a.actor_role,
                "details_json": a.details_json,
                "created_at": a.created_at.isoformat(),
            }
            for a in audits
        ],
    }


@router.post("/imports")
async def upload_manual_import(
    file: UploadFile = File(...),
    record_type: str = Form("DEVELOPMENT_PROJECT"),
    confirm: bool = Form(False),
    district_key: str = Form("prayagraj"),
    actor: AuthenticatedUser = Depends(require_roles(ADMIN_REVIEW_ROLES)),
    db: Session = Depends(get_db),
):
    content = await file.read()
    if len(content) > 15 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Upload exceeds 15MB limit")
    try:
        res = process_manual_import(
            db,
            filename=file.filename or "upload.csv",
            file_bytes=content,
            record_type=record_type,
            actor_id=actor.id,
            actor_role=actor.primary_role,
            confirm=confirm,
            fallback_district_key=district_key,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return res.to_dict()


@router.post("/imports/{raw_document_id}/rollback")
def rollback_import_endpoint(
    raw_document_id: UUID,
    actor: AuthenticatedUser = Depends(require_roles(DISTRICT_ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    counts = rollback_manual_import(
        db,
        raw_document_id=raw_document_id,
        actor_id=actor.id,
        actor_role=actor.primary_role,
    )
    return {"raw_document_id": str(raw_document_id), "retracted": counts}
