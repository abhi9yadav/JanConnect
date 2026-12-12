from typing import Any, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import desc, or_, select
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models.civic import (
    DevelopmentProject,
    GovernmentNotice,
    GovernmentScheme,
    NoticeLocation,
    ProjectEvent,
    ProjectLocation,
    ProjectSource,
    SchemeEligibilityRule,
    SchemeLocation,
    Tender,
)
from backend.app.models.community import CitizenReport
from backend.app.models.geography import GeographicEntity
from backend.app.models.ingestion import RawDocument
from jandata.geolocation.importer import get_descendant_entity_ids, search_geographic_entities

router = APIRouter(tags=["civic-gold"])


class EligibilityCheckIn(BaseModel):
    area_id: Optional[UUID] = None
    category: Optional[str] = None
    keywords: list[str] = Field(default_factory=list)


def _serialize_project(p: DevelopmentProject) -> dict[str, Any]:
    return {
        "id": str(p.id),
        "external_project_reference": p.external_project_reference,
        "project_name": p.project_name,
        "project_name_hi": p.project_name_hi,
        "description": p.description,
        "category": p.category,
        "department": p.department,
        "implementing_agency": p.implementing_agency,
        "financial_year": p.financial_year,
        "funding_scheme": p.funding_scheme,
        "sanctioned_amount": str(p.sanctioned_amount) if p.sanctioned_amount is not None else None,
        "tender_value": str(p.tender_value) if p.tender_value is not None else None,
        "awarded_contract_amount": str(p.awarded_contract_amount) if p.awarded_contract_amount is not None else None,
        "released_amount": str(p.released_amount) if p.released_amount is not None else None,
        "actual_expenditure": str(p.actual_expenditure) if p.actual_expenditure is not None else None,
        "official_status": p.official_status,
        "physical_progress_percent": p.physical_progress_percent,
        "provenance_label": p.provenance_label,
        "verification_status": p.verification_status,
        "source_references": p.source_references,
        "updated_at": p.updated_at.isoformat(),
    }


@router.get("/projects")
def list_published_projects(
    area_id: Optional[UUID] = None,
    category: Optional[str] = None,
    department: Optional[str] = None,
    financial_year: Optional[str] = None,
    official_status: Optional[str] = None,
    q: Optional[str] = None,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(DevelopmentProject).where(DevelopmentProject.publication_state == "PUBLISHED")
    if area_id is not None:
        scope_ids = get_descendant_entity_ids(db, area_id)
        stmt = stmt.join(ProjectLocation, ProjectLocation.project_id == DevelopmentProject.id).where(
            ProjectLocation.entity_id.in_(scope_ids)
        ).distinct()
    if category:
        stmt = stmt.where(DevelopmentProject.category == category.upper())
    if department:
        stmt = stmt.where(DevelopmentProject.department.ilike(f"%{department}%"))
    if financial_year:
        stmt = stmt.where(DevelopmentProject.financial_year == financial_year)
    if official_status:
        stmt = stmt.where(DevelopmentProject.official_status == official_status.upper())
    if q:
        stmt = stmt.where(
            or_(
                DevelopmentProject.project_name.ilike(f"%{q}%"),
                DevelopmentProject.description.ilike(f"%{q}%"),
            )
        )
    rows = list(stmt_res := db.scalars(stmt.order_by(desc(DevelopmentProject.updated_at)).offset(offset).limit(limit)))
    return [_serialize_project(p) for p in rows]


@router.get("/projects/{project_id}")
def get_published_project(project_id: UUID, db: Session = Depends(get_db)):
    proj = db.get(DevelopmentProject, project_id)
    if proj is None or proj.publication_state != "PUBLISHED":
        raise HTTPException(status_code=404, detail="Published project not found")
    locs = []
    for pl in db.scalars(select(ProjectLocation).where(ProjectLocation.project_id == proj.id)):
        ge = db.get(GeographicEntity, pl.entity_id)
        if ge:
            locs.append(
                {
                    "entity_id": str(ge.id),
                    "name_en": ge.name_en,
                    "name_hi": ge.name_hi,
                    "entity_type": ge.entity_type,
                    "certainty": pl.certainty,
                }
            )
    data = _serialize_project(proj)
    data["locations"] = locs
    return data


@router.get("/projects/{project_id}/timeline")
def get_project_timeline(project_id: UUID, db: Session = Depends(get_db)):
    proj = db.get(DevelopmentProject, project_id)
    if proj is None or proj.publication_state != "PUBLISHED":
        raise HTTPException(status_code=404, detail="Published project not found")
    events = list(
        db.scalars(
            select(ProjectEvent)
            .where(ProjectEvent.project_id == project_id)
            .order_by(ProjectEvent.event_date, ProjectEvent.created_at)
        )
    )
    return [
        {
            "id": str(ev.id),
            "event_type": ev.event_type,
            "event_date": ev.event_date.isoformat() if ev.event_date else None,
            "title": ev.title,
            "description": ev.description,
            "provenance_label": ev.provenance_label,
            "source_url": ev.source_url,
            "raw_document_id": str(ev.raw_document_id) if ev.raw_document_id else None,
        }
        for ev in events
    ]


@router.get("/projects/{project_id}/sources")
def get_project_sources(project_id: UUID, db: Session = Depends(get_db)):
    proj = db.get(DevelopmentProject, project_id)
    if proj is None or proj.publication_state != "PUBLISHED":
        raise HTTPException(status_code=404, detail="Published project not found")
    ps_rows = list(db.scalars(select(ProjectSource).where(ProjectSource.project_id == project_id)))
    items = []
    for ps in ps_rows:
        rd = db.get(RawDocument, ps.raw_document_id) if ps.raw_document_id else None
        items.append(
            {
                "source_id": str(ps.source_id),
                "source_url": ps.source_url,
                "raw_document_id": str(ps.raw_document_id) if ps.raw_document_id else None,
                "sha256_checksum": rd.sha256_checksum if rd else None,
                "fetched_at": rd.fetched_at.isoformat() if rd else None,
            }
        )
    return items or proj.source_references


@router.get("/projects/{project_id}/reports")
def get_project_citizen_reports(project_id: UUID, db: Session = Depends(get_db)):
    proj = db.get(DevelopmentProject, project_id)
    if proj is None or proj.publication_state != "PUBLISHED":
        raise HTTPException(status_code=404, detail="Published project not found")
    reports = list(
        db.scalars(
            select(CitizenReport).where(
                CitizenReport.project_id == project_id,
                CitizenReport.review_status == "PUBLISHED",
            )
        )
    )
    return [
        {
            "id": str(r.id),
            "title": r.title,
            "description": r.description,
            "observation_date": r.observation_date.isoformat(),
            "provenance_label": r.provenance_label,
        }
        for r in reports
    ]


@router.get("/notices")
def list_published_notices(
    area_id: Optional[UUID] = None,
    notice_type: Optional[str] = None,
    include_archived: bool = True,
    q: Optional[str] = None,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(GovernmentNotice).where(GovernmentNotice.publication_state == "PUBLISHED")
    if area_id is not None:
        scope_ids = get_descendant_entity_ids(db, area_id)
        stmt = stmt.join(NoticeLocation, NoticeLocation.notice_id == GovernmentNotice.id).where(
            NoticeLocation.entity_id.in_(scope_ids)
        ).distinct()
    if notice_type:
        stmt = stmt.where(GovernmentNotice.notice_type == notice_type.upper())
    if not include_archived:
        stmt = stmt.where(GovernmentNotice.is_archived.is_(False))
    if q:
        stmt = stmt.where(
            or_(
                GovernmentNotice.title.ilike(f"%{q}%"),
                GovernmentNotice.description.ilike(f"%{q}%"),
            )
        )
    rows = list(
        db.scalars(stmt.order_by(desc(GovernmentNotice.published_date), desc(GovernmentNotice.created_at)).offset(offset).limit(limit))
    )
    return [
        {
            "id": str(n.id),
            "notice_type": n.notice_type,
            "title": n.title,
            "title_hi": n.title_hi,
            "description": n.description,
            "department": n.department,
            "published_date": n.published_date.isoformat() if n.published_date else None,
            "expiry_date": n.expiry_date.isoformat() if n.expiry_date else None,
            "is_archived": n.is_archived,
            "source_url": n.source_url,
            "attachment_urls": n.attachment_urls,
        }
        for n in rows
    ]


@router.get("/tenders")
def list_published_tenders(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    q: Optional[str] = None,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(Tender).where(Tender.publication_state == "PUBLISHED")
    if status_filter:
        stmt = stmt.where(Tender.status == status_filter.upper())
    if q:
        stmt = stmt.where(Tender.title.ilike(f"%{q}%"))
    rows = list(db.scalars(stmt.order_by(desc(Tender.published_date), desc(Tender.created_at)).offset(offset).limit(limit)))
    return [
        {
            "id": str(t.id),
            "project_id": str(t.project_id) if t.project_id else None,
            "nit_number": t.nit_number,
            "title": t.title,
            "department": t.department,
            "estimated_value_inr": str(t.estimated_value_inr) if t.estimated_value_inr is not None else None,
            "published_date": t.published_date.isoformat() if t.published_date else None,
            "closing_date": t.closing_date.isoformat() if t.closing_date else None,
            "status": t.status,
            "source_url": t.source_url,
            "attachment_urls": t.attachment_urls,
        }
        for t in rows
    ]


@router.get("/schemes")
def list_published_schemes(
    category: Optional[str] = None,
    area_id: Optional[UUID] = None,
    q: Optional[str] = None,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(GovernmentScheme).where(GovernmentScheme.publication_state == "PUBLISHED")
    if area_id is not None:
        scope_ids = get_descendant_entity_ids(db, area_id)
        stmt = stmt.join(SchemeLocation, SchemeLocation.scheme_id == GovernmentScheme.id).where(
            SchemeLocation.entity_id.in_(scope_ids)
        ).distinct()
    if category:
        stmt = stmt.where(GovernmentScheme.category == category.upper())
    if q:
        stmt = stmt.where(
            or_(GovernmentScheme.name.ilike(f"%{q}%"), GovernmentScheme.summary.ilike(f"%{q}%"))
        )
    rows = list(db.scalars(stmt.order_by(GovernmentScheme.name).offset(offset).limit(limit)))
    return [
        {
            "id": str(s.id),
            "name": s.name,
            "name_hi": s.name_hi,
            "department": s.department,
            "category": s.category,
            "summary": s.summary,
            "official_application_url": s.official_application_url,
            "last_reviewed_at": s.last_reviewed_at.isoformat() if s.last_reviewed_at else None,
            "source_references": s.source_references,
        }
        for s in rows
    ]


@router.get("/schemes/{scheme_id}")
def get_published_scheme(scheme_id: UUID, db: Session = Depends(get_db)):
    s = db.get(GovernmentScheme, scheme_id)
    if s is None or s.publication_state != "PUBLISHED":
        raise HTTPException(status_code=404, detail="Published scheme not found")
    rules = list(db.scalars(select(SchemeEligibilityRule).where(SchemeEligibilityRule.scheme_id == s.id)))
    return {
        "id": str(s.id),
        "name": s.name,
        "name_hi": s.name_hi,
        "department": s.department,
        "category": s.category,
        "summary": s.summary,
        "summary_hi": s.summary_hi,
        "benefits_text": s.benefits_text,
        "required_documents": s.required_documents,
        "application_process": s.application_process,
        "official_application_url": s.official_application_url,
        "effective_from": s.effective_from.isoformat() if s.effective_from else None,
        "effective_to": s.effective_to.isoformat() if s.effective_to else None,
        "last_reviewed_at": s.last_reviewed_at.isoformat() if s.last_reviewed_at else None,
        "source_references": s.source_references,
        "eligibility_rules": [
            {"rule_key": r.rule_key, "description": r.rule_description} for r in rules
        ],
        "disclaimer": "Informational summary only. Final eligibility is decided exclusively by the concerned government department.",
    }


@router.post("/schemes/eligibility")
def check_scheme_eligibility(body: EligibilityCheckIn, db: Session = Depends(get_db)):
    stmt = select(GovernmentScheme).where(GovernmentScheme.publication_state == "PUBLISHED")
    if body.category:
        stmt = stmt.where(GovernmentScheme.category == body.category.upper())
    if body.area_id is not None:
        stmt = stmt.join(SchemeLocation, SchemeLocation.scheme_id == GovernmentScheme.id).where(
            SchemeLocation.entity_id == body.area_id
        )
    schemes = list(db.scalars(stmt))
    kws = [k.lower() for k in body.keywords if k.strip()]
    if kws:
        schemes = [
            s for s in schemes
            if any(k in f"{s.name} {s.summary or ''} {s.benefits_text or ''}".lower() for k in kws)
        ]
    return {
        "disclaimer": "Informational match only; JanConnect does not guarantee eligibility or scheme approval.",
        "matches": [
            {
                "id": str(s.id),
                "name": s.name,
                "category": s.category,
                "official_application_url": s.official_application_url,
                "source_references": s.source_references,
            }
            for s in schemes
        ],
    }


@router.get("/search")
def unified_search(
    q: str = Query(..., min_length=1, max_length=120),
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    geos = search_geographic_entities(db, q, limit=limit)
    projects = list(
        db.scalars(
            select(DevelopmentProject)
            .where(
                DevelopmentProject.publication_state == "PUBLISHED",
                or_(
                    DevelopmentProject.project_name.ilike(f"%{q}%"),
                    DevelopmentProject.description.ilike(f"%{q}%"),
                ),
            )
            .limit(limit)
        )
    )
    notices = list(
        db.scalars(
            select(GovernmentNotice)
            .where(
                GovernmentNotice.publication_state == "PUBLISHED",
                GovernmentNotice.title.ilike(f"%{q}%"),
            )
            .limit(limit)
        )
    )
    tenders = list(
        db.scalars(
            select(Tender)
            .where(Tender.publication_state == "PUBLISHED", Tender.title.ilike(f"%{q}%"))
            .limit(limit)
        )
    )
    schemes = list(
        db.scalars(
            select(GovernmentScheme)
            .where(GovernmentScheme.publication_state == "PUBLISHED", GovernmentScheme.name.ilike(f"%{q}%"))
            .limit(limit)
        )
    )
    return {
        "query": q,
        "geography": [
            {"id": str(g.id), "name_en": g.name_en, "name_hi": g.name_hi, "entity_type": g.entity_type}
            for g in geos
        ],
        "projects": [{"id": str(p.id), "project_name": p.project_name, "category": p.category} for p in projects],
        "notices": [{"id": str(n.id), "title": n.title, "notice_type": n.notice_type} for n in notices],
        "tenders": [{"id": str(t.id), "title": t.title, "nit_number": t.nit_number} for t in tenders],
        "schemes": [{"id": str(s.id), "name": s.name, "category": s.category} for s in schemes],
    }


@router.get("/feed")
def local_civic_feed(
    area_ids: Optional[str] = Query(default=None, description="Comma-separated geographic entity UUIDs"),
    item_type: Optional[str] = Query(default=None, description="PROJECT | NOTICE | TENDER | SCHEME"),
    category: Optional[str] = None,
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Unified hyperlocal feed across published official projects, notices, tenders, and schemes."""
    scope_ids: set[UUID] = set()
    if area_ids:
        for raw_id in area_ids.split(","):
            raw_id = raw_id.strip()
            if not raw_id:
                continue
            try:
                uid = UUID(raw_id)
                scope_ids.update(get_descendant_entity_ids(db, uid))
            except ValueError:
                continue

    feed_items: list[dict[str, Any]] = []
    want = item_type.upper() if item_type else None

    if want in {None, "PROJECT"}:
        p_stmt = select(DevelopmentProject).where(DevelopmentProject.publication_state == "PUBLISHED")
        if scope_ids:
            p_stmt = p_stmt.join(ProjectLocation, ProjectLocation.project_id == DevelopmentProject.id).where(
                ProjectLocation.entity_id.in_(scope_ids)
            ).distinct()
        if category:
            p_stmt = p_stmt.where(DevelopmentProject.category == category.upper())
        for p in db.scalars(p_stmt.order_by(desc(DevelopmentProject.updated_at)).limit(limit)):
            feed_items.append(
                {
                    "id": str(p.id),
                    "item_type": "PROJECT",
                    "origin": "OFFICIAL_RECORD",
                    "title": p.project_name,
                    "title_hi": p.project_name_hi,
                    "summary": p.description,
                    "category": p.category,
                    "department": p.department,
                    "status": p.official_status,
                    "date": (p.proposed_start_date or p.updated_at.date()).isoformat(),
                    "source_url": (p.source_references[0].get("source_url") if p.source_references else None),
                    "href": f"/projects/{p.id}",
                }
            )

    if want in {None, "NOTICE"} and not category:
        n_stmt = select(GovernmentNotice).where(GovernmentNotice.publication_state == "PUBLISHED")
        if scope_ids:
            n_stmt = n_stmt.join(NoticeLocation, NoticeLocation.notice_id == GovernmentNotice.id).where(
                NoticeLocation.entity_id.in_(scope_ids)
            ).distinct()
        for n in db.scalars(n_stmt.order_by(desc(GovernmentNotice.published_date), desc(GovernmentNotice.created_at)).limit(limit)):
            feed_items.append(
                {
                    "id": str(n.id),
                    "item_type": "NOTICE",
                    "origin": "OFFICIAL_RECORD",
                    "title": n.title,
                    "title_hi": n.title_hi,
                    "summary": n.description,
                    "category": n.notice_type,
                    "department": n.department,
                    "status": "ARCHIVED" if n.is_archived else "ACTIVE",
                    "date": (n.published_date or n.created_at.date()).isoformat(),
                    "source_url": n.source_url,
                    "href": "/notices",
                }
            )

    if want in {None, "TENDER"} and not category:
        t_stmt = select(Tender).where(Tender.publication_state == "PUBLISHED")
        for t in db.scalars(t_stmt.order_by(desc(Tender.published_date), desc(Tender.created_at)).limit(limit)):
            feed_items.append(
                {
                    "id": str(t.id),
                    "item_type": "TENDER",
                    "origin": "OFFICIAL_RECORD",
                    "title": t.title,
                    "title_hi": None,
                    "summary": f"NIT: {t.nit_number}" if t.nit_number else None,
                    "category": "TENDER",
                    "department": t.department,
                    "status": t.status,
                    "date": (t.published_date or t.created_at.date()).isoformat(),
                    "source_url": t.source_url,
                    "href": f"/projects/{t.project_id}" if t.project_id else "/tenders",
                }
            )

    if want in {None, "SCHEME"}:
        s_stmt = select(GovernmentScheme).where(GovernmentScheme.publication_state == "PUBLISHED")
        if category:
            s_stmt = s_stmt.where(GovernmentScheme.category == category.upper())
        for s in db.scalars(s_stmt.order_by(desc(GovernmentScheme.updated_at)).limit(limit)):
            feed_items.append(
                {
                    "id": str(s.id),
                    "item_type": "SCHEME",
                    "origin": "OFFICIAL_RECORD",
                    "title": s.name,
                    "title_hi": s.name_hi,
                    "summary": s.summary,
                    "category": s.category,
                    "department": s.department,
                    "status": "ACTIVE",
                    "date": s.updated_at.date().isoformat(),
                    "source_url": s.official_application_url,
                    "href": f"/schemes/{s.id}",
                }
            )

    feed_items.sort(key=lambda x: x["date"], reverse=True)
    return {"items": feed_items[:limit], "total": len(feed_items)}
