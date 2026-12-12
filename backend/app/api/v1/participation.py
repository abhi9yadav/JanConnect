from datetime import date, datetime, timezone
from typing import Optional
from uuid import UUID

from backend.app.api.v1.issues import normalize, save_photo, photo_info, PHOTO_TYPES
from backend.app.api.v1.notifications import emit_notification
from backend.app.modules.moderation.service import MAX_UPLOAD_BYTES
from fastapi import BackgroundTasks, APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.rate_limit import rate_limit_dependency
from backend.app.models.civic import DevelopmentProject
from backend.app.models.community import (
    Comment,
    CitizenReport,
    MediaAttachment,
    ModerationReport,
    Post,
    PublicDemand,
    Reaction,
)
from backend.app.models.geography import GeographicEntity
from backend.app.models.verification import AuditLog, ReviewTask
from backend.app.modules.authentication.security import (
    AuthenticatedUser,
    get_current_user,
    require_roles,
)
from backend.app.modules.moderation.service import (
    MODERATION_ROLES,
    check_and_scrub_text,
    validate_and_store_citizen_upload,
)

router = APIRouter(tags=["citizen-participation"])

OFFICIAL_GRIEVANCE_PORTAL = "https://jansunwai.up.nic.in/"


class DemandCreateIn(BaseModel):
    entity_id: UUID
    category: str = Field(..., min_length=2, max_length=64)
    title: str = Field(..., min_length=4, max_length=300)
    description: str = Field(..., min_length=5, max_length=3000)


class ModerationResolveIn(BaseModel):
    action: str = Field(..., pattern="^(DISMISS|REMOVE_CONTENT|RESTORE_CONTENT)$")
    notes: Optional[str] = None


class CitizenReportDecisionIn(BaseModel):
    decision: str = Field(..., pattern="^(PUBLISH|REJECT|DISPUTE)$")
    notes: Optional[str] = None


@router.post(
    "/citizen-reports",
    dependencies=[Depends(rate_limit_dependency("citizen_report", 10, 60))],
)
async def submit_citizen_report(
    entity_id: UUID = Form(...),
    title: str = Form(..., min_length=4, max_length=300),
    description: str = Form(..., min_length=5, max_length=4000),
    observation_date: date = Form(...),
    project_id: Optional[UUID] = Form(None),
    latitude: Optional[float] = Form(None),
    longitude: Optional[float] = Form(None),
    attachment: Optional[UploadFile] = File(None),
    before_photo: Optional[UploadFile] = File(None),
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if db.get(GeographicEntity, entity_id) is None:
        raise HTTPException(status_code=404, detail="Area entity not found")
    if project_id is not None and db.get(DevelopmentProject, project_id) is None:
        raise HTTPException(status_code=404, detail="Linked project not found")

    clean_title, t_flag, title_reason = check_and_scrub_text(title)
    clean_desc, d_flag, desc_reason = check_and_scrub_text(description)

    # Check duplicate submission by same user for same area/date/title
    if len(clean_title) < 4 or len(clean_desc) < 5 or not normalize(clean_title):
        raise HTTPException(422, "Enter a title and description")
    dup = db.scalars(
        select(CitizenReport).where(
            CitizenReport.author_id == current.id,
            CitizenReport.entity_id == entity_id,
            CitizenReport.observation_date == observation_date,
        )
    )
    if any(normalize(other.title) == normalize(clean_title) for other in dup):
        raise HTTPException(status_code=409, detail="Duplicate citizen report already submitted")

    report = CitizenReport(
        project_id=project_id,
        entity_id=entity_id,
        author_id=current.id,
        title=clean_title,
        description=clean_desc,
        observation_date=observation_date,
        latitude=latitude,
        longitude=longitude,
        provenance_label="CITIZEN_REPORTED",
        review_status="PENDING",
    )
    db.add(report)
    db.flush()

    if before_photo is not None:
        save_photo(db, report, "ISSUE_BEFORE", await before_photo.read(MAX_UPLOAD_BYTES + 1))
    if attachment is not None and attachment.filename:
        raw_bytes = await attachment.read(MAX_UPLOAD_BYTES + 1)
        storage_uri, sha256, byte_size = validate_and_store_citizen_upload(
            filename=attachment.filename,
            content=raw_bytes,
            content_type=attachment.content_type or "application/octet-stream",
        )
        db.add(
            MediaAttachment(
                owner_id=current.id,
                target_type="CITIZEN_REPORT",
                target_id=report.id,
                storage_uri=storage_uri,
                content_type=attachment.content_type or "application/octet-stream",
                sha256_checksum=sha256,
                byte_size=byte_size,
                scan_status="CHECKED",
            )
        )

    db.add(
        ReviewTask(
            target_type="CITIZEN_REPORT",
            target_id=report.id,
            reason=title_reason or desc_reason or "CITIZEN_REPORT_VERIFICATION",
            status="PENDING",
            notes="Citizen ground reality observation awaiting moderation/review; never alters official project status.",
        )
    )
    db.commit()
    return {
        "id": str(report.id),
        "provenance_label": report.provenance_label,
        "review_status": report.review_status,
        "privacy_notice": "Do not photograph private individuals or personal identity documents.",
    }


@router.get("/citizen-reports")
def list_citizen_reports(
    entity_id: Optional[UUID] = None,
    project_id: Optional[UUID] = None,
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
):
    stmt = select(CitizenReport).where(CitizenReport.review_status == "PUBLISHED")
    if entity_id is not None:
        stmt = stmt.where(CitizenReport.entity_id == entity_id)
    if project_id is not None:
        stmt = stmt.where(CitizenReport.project_id == project_id)
    rows = list(db.scalars(stmt.order_by(desc(CitizenReport.observation_date)).limit(limit)))
    progress = {}
    for event in db.scalars(select(AuditLog).where(
            AuditLog.target_type == "CITIZEN_REPORT", AuditLog.target_id.in_([r.id for r in rows]),
            AuditLog.action.in_(["CITIZEN_REPORT_STILL_OPEN","CITIZEN_REPORT_IMPROVING","CITIZEN_REPORT_RESOLVED"])
    ).order_by(AuditLog.created_at.desc())):
        progress.setdefault(event.target_id, event.action.removeprefix("CITIZEN_REPORT_"))
    return [
        {
            "id": str(r.id),
            "project_id": str(r.project_id) if r.project_id else None,
            "entity_id": str(r.entity_id),
            "title": r.title,
            "description": r.description,
            "observation_date": r.observation_date.isoformat(),
            "provenance_label": r.provenance_label,
            "review_status": r.review_status,
            "citizen_progress": progress.get(r.id),
        }
        for r in rows
    ]


@router.get("/citizen-reports/mine")
def my_reports(entity_id: Optional[UUID] = None, current: AuthenticatedUser = Depends(get_current_user),
               db: Session = Depends(get_db)):
    reports = db.scalars(select(CitizenReport).where(
        CitizenReport.author_id == current.id, CitizenReport.entity_id == entity_id if entity_id else True
    ).order_by(desc(CitizenReport.created_at)).limit(100)).all()
    def utc(value):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    timeline = {r.id: [{"status": "PENDING", "at": utc(r.created_at)}] for r in reports}
    photos = {r.id: [] for r in reports}
    for photo in db.scalars(select(MediaAttachment).where(MediaAttachment.target_id.in_(list(photos)),
            MediaAttachment.target_type.in_(PHOTO_TYPES), MediaAttachment.owner_id == current.id)):
        photos[photo.target_id].append(photo_info(photo))
    for event in db.scalars(select(AuditLog).where(
        AuditLog.target_id.in_(list(timeline)), AuditLog.target_type == "CITIZEN_REPORT"
    ).order_by(AuditLog.created_at)):
        timeline[event.target_id].append({"status": event.action.removeprefix("CITIZEN_REPORT_"),
                                         "at": utc(event.created_at)})
    return [{"id": r.id, "title": r.title, "review_status": r.review_status,
             "entity_id": r.entity_id, "description": r.description, "photos": photos[r.id],
             "timeline": timeline[r.id]} for r in reports]


@router.post("/citizen-reports/{report_id}/progress",
             dependencies=[Depends(rate_limit_dependency("report_progress", 15, 60))])
def report_progress(report_id: UUID, status: str = Query(pattern="^(STILL_OPEN|IMPROVING|RESOLVED)$"),
                    current: AuthenticatedUser = Depends(get_current_user), db: Session = Depends(get_db)):
    report = db.scalar(select(CitizenReport).where(
        CitizenReport.id == report_id, CitizenReport.author_id == current.id).with_for_update())
    if report is None:
        raise HTTPException(404, "Report not found")
    if report.review_status != "PUBLISHED":
        raise HTTPException(409, "Only published reports can receive progress updates")
    db.add(AuditLog(actor_id=current.id, actor_role=current.primary_role, target_id=report_id,
                    target_type="CITIZEN_REPORT", action="CITIZEN_REPORT_" + status))
    db.commit()
    return {"id": report_id, "citizen_progress": status}


@router.get("/citizen-reports/{report_id}")
def get_citizen_report(report_id: UUID, db: Session = Depends(get_db)):
    rep = db.get(CitizenReport, report_id)
    if rep is None or rep.review_status != "PUBLISHED":
        raise HTTPException(status_code=404, detail="Published citizen report not found")
    return {
        "id": str(rep.id),
        "project_id": str(rep.project_id) if rep.project_id else None,
        "entity_id": str(rep.entity_id),
        "title": rep.title,
        "description": rep.description,
        "observation_date": rep.observation_date.isoformat(),
        "provenance_label": rep.provenance_label,
        "review_status": rep.review_status,
    }


@router.get("/demands")
def list_public_demands(
    entity_id: Optional[UUID] = None,
    category: Optional[str] = None,
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
):
    stmt = select(PublicDemand)
    if entity_id is not None:
        stmt = stmt.where(PublicDemand.entity_id == entity_id)
    if category:
        stmt = stmt.where(PublicDemand.category == category.upper())
    rows = list(db.scalars(stmt.order_by(desc(PublicDemand.support_count), desc(PublicDemand.created_at)).limit(limit)))
    return {
        "disclaimer": (
            "Support counts reflect JanConnect platform participation, not a representative survey "
            "or official government decision. Submitting a demand here is not an official government grievance."
        ),
        "official_grievance_portal": OFFICIAL_GRIEVANCE_PORTAL,
        "items": [
            {
                "id": str(d.id),
                "entity_id": str(d.entity_id),
                "category": d.category,
                "title": d.title,
                "description": d.description,
                "support_count": d.support_count,
                "status": d.status,
                "created_at": d.created_at.isoformat(),
            }
            for d in rows
        ],
    }


@router.post(
    "/demands",
    dependencies=[Depends(rate_limit_dependency("create_demand", 10, 60))],
)
def create_public_demand(
    body: DemandCreateIn,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if db.get(GeographicEntity, body.entity_id) is None:
        raise HTTPException(status_code=404, detail="Area entity not found")
    clean_title, _, _ = check_and_scrub_text(body.title)
    clean_desc, _, _ = check_and_scrub_text(body.description)

    demand = PublicDemand(
        entity_id=body.entity_id,
        author_id=current.id,
        category=body.category.upper(),
        title=clean_title,
        description=clean_desc,
        support_count=1,
        status="OPEN",
    )
    db.add(demand)
    db.flush()
    db.add(
        Reaction(
            user_id=current.id,
            target_type="PUBLIC_DEMAND",
            target_id=demand.id,
            reaction_type="SUPPORT",
        )
    )
    db.commit()
    return {
        "id": str(demand.id),
        "title": demand.title,
        "support_count": demand.support_count,
        "official_grievance_portal": OFFICIAL_GRIEVANCE_PORTAL,
    }


@router.post("/demands/{demand_id}/support")
def toggle_demand_support(
    demand_id: UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    demand = db.get(PublicDemand, demand_id)
    if demand is None:
        raise HTTPException(status_code=404, detail="Public demand not found")
    existing = db.scalar(
        select(Reaction).where(
            Reaction.user_id == current.id,
            Reaction.target_type == "PUBLIC_DEMAND",
            Reaction.target_id == demand_id,
            Reaction.reaction_type == "SUPPORT",
        )
    )
    if existing is None:
        db.add(
            Reaction(
                user_id=current.id,
                target_type="PUBLIC_DEMAND",
                target_id=demand_id,
                reaction_type="SUPPORT",
            )
        )
        demand.support_count += 1
        supported = True
    else:
        db.delete(existing)
        demand.support_count = max(0, demand.support_count - 1)
        supported = False
    db.commit()
    return {"id": str(demand.id), "supported": supported, "support_count": demand.support_count}


@router.get("/moderation/issues")
def pending_issues(actor=Depends(require_roles(MODERATION_ROLES)), db: Session = Depends(get_db)):
    rows = db.execute(select(CitizenReport, ReviewTask.reason).join(ReviewTask,
        ReviewTask.target_id == CitizenReport.id).where(ReviewTask.target_type == "CITIZEN_REPORT",
        ReviewTask.status == "PENDING", CitizenReport.review_status == "PENDING")
        .order_by(CitizenReport.created_at).limit(100))
    return [{"id": r.id, "title": r.title, "body": r.description, "reason_category": reason,
             "observation_date": r.observation_date} for r, reason in rows]


@router.get("/moderation/reports")
def list_moderation_reports(
    status_filter: str = Query(default="OPEN"),
    _: AuthenticatedUser = Depends(require_roles(MODERATION_ROLES)),
    db: Session = Depends(get_db),
):
    stmt = select(ModerationReport).order_by(desc(ModerationReport.created_at))
    if status_filter != "ALL":
        stmt = stmt.where(ModerationReport.status == status_filter)
    reports = list(db.scalars(stmt.limit(100)))
    content = {}
    for kind, model in (("POST", Post), ("COMMENT", Comment)):
        ids = [r.target_id for r in reports if r.target_type == kind]
        for item in db.scalars(select(model).where(model.id.in_(ids))):
            content[(kind, item.id)] = {"title": getattr(item, "title", None), "body": item.body,
                                        "moderation_status": item.moderation_status}
    return [
        {
            "id": str(r.id),
            "target_type": r.target_type,
            "target_id": str(r.target_id),
            **content.get((r.target_type, r.target_id), {}),
            "reason_category": r.reason_category,
            "details": r.details,
            "status": r.status,
            "created_at": r.created_at.isoformat(),
        }
        for r in reports
    ]


@router.post("/moderation/reports/{report_id}/resolve")
def resolve_moderation_report(
    report_id: UUID,
    body: ModerationResolveIn,
    actor: AuthenticatedUser = Depends(require_roles(MODERATION_ROLES)),
    db: Session = Depends(get_db),
):
    rep = db.get(ModerationReport, report_id)
    if rep is None:
        raise HTTPException(status_code=404, detail="Moderation report not found")

    if rep.status != "OPEN":
        raise HTTPException(409, "Already reviewed")
    if rep.target_type in ("POST", "COMMENT"):
        post = db.get(Post if rep.target_type == "POST" else Comment, rep.target_id)
        if post is not None:
            if body.action == "REMOVE_CONTENT":
                post.moderation_status = "REMOVED"
            elif body.action == "RESTORE_CONTENT" or (body.action == "DISMISS" and post.moderation_status == "PENDING_MODERATION"):
                post.moderation_status = "PUBLISHED"

    rep.status = "RESOLVED"
    db.add(
        AuditLog(
            actor_id=actor.id,
            actor_role=actor.primary_role,
            action=f"MODERATION_{body.action}",
            target_type=rep.target_type,
            target_id=rep.target_id,
            details_json={"report_id": str(rep.id), "notes": body.notes},
        )
    )
    db.commit()
    return {"report_id": str(rep.id), "status": rep.status, "action": body.action}


@router.post("/moderation/citizen-reports/{report_id}/decide")
def decide_citizen_report(
    tasks: BackgroundTasks,
    report_id: UUID,
    body: CitizenReportDecisionIn,
    actor: AuthenticatedUser = Depends(require_roles(MODERATION_ROLES)),
    db: Session = Depends(get_db),
):
    rep = db.get(CitizenReport, report_id)
    if rep is None:
        raise HTTPException(status_code=404, detail="Citizen report not found")

    if body.decision == "PUBLISH":
        rep.review_status = "PUBLISHED"
        rep.provenance_label = "CITIZEN_REPORTED"
    elif body.decision == "REJECT":
        rep.review_status = "REJECTED"
    else:
        rep.review_status = "DISPUTED"
        rep.provenance_label = "DISPUTED"

    for rt in db.scalars(
        select(ReviewTask).where(
            ReviewTask.target_type == "CITIZEN_REPORT",
            ReviewTask.target_id == rep.id,
            ReviewTask.status == "PENDING",
        )
    ):
        rt.status = body.decision
        rt.assigned_to = actor.id
        rt.resolved_at = datetime.now(timezone.utc)

    db.add(
        AuditLog(
            actor_id=actor.id,
            actor_role=actor.primary_role,
            action=f"CITIZEN_REPORT_{body.decision}",
            target_type="CITIZEN_REPORT",
            target_id=rep.id,
            details_json={"notes": body.notes},
        )
    )
    emit_notification(db, user_id=rep.author_id, category="ISSUE_UPDATE", title="Citizen report reviewed",
                      body=f"{rep.title[:100]} · {rep.review_status}", link_url=f"/issues?mine=1&report={rep.id}", tasks=tasks)
    db.commit()
    return {"id": str(rep.id), "review_status": rep.review_status, "provenance_label": rep.provenance_label}
