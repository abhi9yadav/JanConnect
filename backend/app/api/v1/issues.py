"""Area-scoped citizen observations. Never update official project records."""
import hashlib
import io
import unicodedata
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from PIL import Image, ImageOps
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.rate_limit import rate_limit_dependency
from backend.app.models.community import CitizenReport, MediaAttachment, Reaction
from backend.app.models.verification import AuditLog
from backend.app.modules.authentication.security import AuthenticatedUser, get_current_user, require_roles
from backend.app.modules.moderation.service import MAX_UPLOAD_BYTES, MODERATION_ROLES, validate_and_store_citizen_upload

router = APIRouter(tags=["local issues"])
PHOTO_TYPES = ("ISSUE_BEFORE", "ISSUE_AFTER")


def normalize(value):
    text = unicodedata.normalize("NFKC", value).casefold()
    return "".join(ch for ch in text if unicodedata.category(ch)[0] in "LMN")


@router.get("/issues/similar")
def similar(entity_id: UUID, title: str = Query(min_length=4, max_length=300),
            current: AuthenticatedUser = Depends(get_current_user), db: Session = Depends(get_db)):
    query = normalize(title)
    if len(query) < 3:
        return []
    candidates = db.scalars(select(CitizenReport).where(
        CitizenReport.entity_id == entity_id,
        (CitizenReport.review_status == "PUBLISHED") | (CitizenReport.author_id == current.id),
        CitizenReport.created_at >= datetime.now(timezone.utc) - timedelta(days=90)
    ).order_by(CitizenReport.created_at.desc()).limit(500))
    matches = []
    for row in candidates:
        score = SequenceMatcher(None, query, normalize(row.title), autojunk=False).ratio()
        if score >= 0.8:
            matches.append((score, {"id": row.id, "title": row.title, "date": row.observation_date}))
    return [item for _, item in sorted(matches, key=lambda m: -m[0])[:5]]


@router.get("/issues/trending")
def trending(entity_id: UUID, db: Session = Depends(get_db)):
    cutoff = datetime.now(timezone.utc) - timedelta(days=7)
    votes = func.count(Reaction.id)
    stmt = select(CitizenReport, votes).outerjoin(Reaction, (
        (Reaction.target_id == CitizenReport.id) & (Reaction.target_type == "CITIZEN_REPORT") &
        (Reaction.reaction_type == "SUPPORT") & (Reaction.created_at >= cutoff)
    )).where(CitizenReport.entity_id == entity_id, CitizenReport.review_status == "PUBLISHED"
    ).group_by(CitizenReport.id).having((votes > 0) | (CitizenReport.created_at >= cutoff)
    ).order_by(votes.desc(), CitizenReport.created_at.desc()).limit(30)
    return [{"id": r.id, "title": r.title, "description": r.description, "supports": count,
             "observation_date": r.observation_date} for r, count in db.execute(stmt)]


@router.post("/issues/{report_id}/support", dependencies=[Depends(rate_limit_dependency("issue_support", 30, 60))])
def support(report_id: UUID, current: AuthenticatedUser = Depends(get_current_user), db: Session = Depends(get_db)):
    report = db.scalar(select(CitizenReport).where(CitizenReport.id == report_id,
        CitizenReport.review_status == "PUBLISHED").with_for_update())
    if not report:
        raise HTTPException(404, "Issue unavailable")
    match = dict(user_id=current.id, target_type="CITIZEN_REPORT", target_id=report_id, reaction_type="SUPPORT")
    prior = db.scalar(select(Reaction).filter_by(**match))
    if prior:
        db.delete(prior)
    else:
        db.add(Reaction(**match))
    db.commit()
    return {"supported": prior is None}


def clean_photo(content):
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Maximum photo size is 5 MB")
    try:
        with Image.open(io.BytesIO(content), formats=["JPEG", "PNG", "WEBP"]) as image:
            if image.width * image.height > 25000000 or getattr(image, "is_animated", False):
                raise ValueError
            image.thumbnail((1920, 1920))
            clean = ImageOps.exif_transpose(image).convert("RGB")
            clean.info.clear()
            output = io.BytesIO()
            clean.save(output, format="JPEG", quality=85)
            return output.getvalue()
    except (ValueError, OSError, SyntaxError, Image.DecompressionBombError):
        raise HTTPException(400, "Choose a valid JPEG, PNG or WebP photo")


def save_photo(db, report, stage, content):
    clean = clean_photo(content)
    previous = db.scalars(select(MediaAttachment).where(MediaAttachment.target_id == report.id,
        MediaAttachment.target_type.in_(PHOTO_TYPES))).all()
    if any(p.sha256_checksum == hashlib.sha256(clean).hexdigest() or
           (p.target_type == stage and p.scan_status in ("PENDING", "APPROVED")) for p in previous):
        raise HTTPException(409, "Duplicate photo or stage already supplied")
    uri, sha, size = validate_and_store_citizen_upload(filename="photo.jpg", content=clean, content_type="image/jpeg")
    photo = MediaAttachment(owner_id=report.author_id, target_type=stage, target_id=report.id,
        storage_uri=uri, sha256_checksum=sha, byte_size=size, content_type="image/jpeg", scan_status="PENDING")
    db.add(photo)
    db.flush()
    return photo


@router.post("/issues/{report_id}/photos", dependencies=[Depends(rate_limit_dependency("issue_photos", 8, 60))])
async def upload(report_id: UUID, stage: str = Query(pattern="^(BEFORE|AFTER)$"), photo: UploadFile = File(...),
                 current: AuthenticatedUser = Depends(get_current_user), db: Session = Depends(get_db)):
    report = db.scalar(select(CitizenReport).where(CitizenReport.id == report_id,
        CitizenReport.author_id == current.id).with_for_update())
    if not report or report.review_status not in ("PENDING", "PUBLISHED"):
        raise HTTPException(404, "Issue unavailable")
    item = save_photo(db, report, "ISSUE_" + stage, await photo.read(MAX_UPLOAD_BYTES + 1))
    db.add(AuditLog(actor_id=current.id, actor_role=current.primary_role, target_type="CITIZEN_REPORT",
                    target_id=report.id, action="CITIZEN_REPORT_" + stage + "_UPLOADED"))
    db.commit()
    return {"id": item.id, "status": item.scan_status}


def photo_info(item):
    return {"id": item.id, "stage": item.target_type[6:], "status": item.scan_status, "report_id": item.target_id}


@router.get("/issues/{report_id}/photos")
def gallery(report_id: UUID, db: Session = Depends(get_db)):
    report = db.get(CitizenReport, report_id)
    if not report or report.review_status != "PUBLISHED":
        raise HTTPException(404, "Issue unavailable")
    return [photo_info(p) for p in db.scalars(select(MediaAttachment).where(
        MediaAttachment.target_id == report_id, MediaAttachment.target_type.in_(PHOTO_TYPES),
        MediaAttachment.scan_status == "APPROVED"))]


def image_response(photo):
    path = Path(photo.storage_uri.removeprefix("file://")).resolve()
    if not path.is_relative_to(Path("data/citizen_media").resolve()) or not path.is_file():
        raise HTTPException(404, "Image unavailable")
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != photo.sha256_checksum:
        raise HTTPException(404, "Image unavailable")
    return Response(content, media_type="image/jpeg", headers={"Cache-Control": "private, no-store"})


@router.get("/issue-photos/{photo_id}")
def public_photo(photo_id: UUID, db: Session = Depends(get_db)):
    photo = db.get(MediaAttachment, photo_id)
    if photo and photo.target_type in PHOTO_TYPES and photo.scan_status == "APPROVED":
        report = db.get(CitizenReport, photo.target_id)
        if report and report.review_status == "PUBLISHED":
            return image_response(photo)
    raise HTTPException(404, "Image unavailable")


@router.get("/moderation/issue-photos")
def pending_photos(actor=Depends(require_roles(MODERATION_ROLES)), db: Session = Depends(get_db)):
    return [{**photo_info(p), "title": title} for p, title in db.execute(
        select(MediaAttachment, CitizenReport.title).join(CitizenReport, CitizenReport.id == MediaAttachment.target_id)
        .where(MediaAttachment.target_type.in_(PHOTO_TYPES), MediaAttachment.scan_status == "PENDING")
        .order_by(MediaAttachment.created_at).limit(100))]


@router.get("/moderation/issue-photos/{photo_id}")
def preview(photo_id: UUID, actor=Depends(require_roles(MODERATION_ROLES)), db: Session = Depends(get_db)):
    photo = db.get(MediaAttachment, photo_id)
    if not photo or photo.target_type not in PHOTO_TYPES:
        raise HTTPException(404, "Image unavailable")
    return image_response(photo)


@router.post("/moderation/issue-photos/{photo_id}")
def review_photo(photo_id: UUID, decision: str = Query(pattern="^(APPROVED|REJECTED)$"),
                 actor=Depends(require_roles(MODERATION_ROLES)), db: Session = Depends(get_db)):
    photo = db.scalar(select(MediaAttachment).where(MediaAttachment.id == photo_id,
        MediaAttachment.target_type.in_(PHOTO_TYPES), MediaAttachment.scan_status == "PENDING").with_for_update())
    if not photo:
        raise HTTPException(404, "Pending photo unavailable")
    photo.scan_status = decision
    db.add(AuditLog(actor_id=actor.id, actor_role=actor.primary_role, target_type="CITIZEN_REPORT",
                    target_id=photo.target_id, action="CITIZEN_REPORT_" + photo.target_type[6:] + "_" + decision,
                    details_json={"photo_id": str(photo_id)}))
    db.commit()
    return photo_info(photo)
