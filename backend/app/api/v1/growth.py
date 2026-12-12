from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.database import get_db
from backend.app.models.civic import (
    DevelopmentProject,
    GovernmentNotice,
    GovernmentScheme,
    ProjectLocation,
    Tender,
)
from backend.app.models.community import (
    CitizenReport,
    Community,
    Post,
    PublicDemand,
    UserLocation,
)
from backend.app.models.geography import GeographicEntity
from jandata.geolocation.importer import get_descendant_entity_ids

router = APIRouter(tags=["growth-and-analytics"])


@router.get("/share/projects/{project_id}")
def share_project_summary(project_id: UUID, db: Session = Depends(get_db)):
    p = db.get(DevelopmentProject, project_id)
    if p is None or p.publication_state != "PUBLISHED":
        raise HTTPException(status_code=404, detail="Published project not found")
    return {
        "title": p.project_name,
        "title_hi": p.project_name_hi,
        "category": p.category,
        "official_status": p.official_status,
        "sanctioned_amount": str(p.sanctioned_amount) if p.sanctioned_amount is not None else "Information not available",
        "tender_value": str(p.tender_value) if p.tender_value is not None else "Information not available",
        "source_url": p.source_references[0].get("source_url") if p.source_references else None,
        "share_path": f"/projects/{p.id}",
        "share_text_hi": f"{p.project_name} | स्थिति: {p.official_status} | स्रोत-आधारित जानकारी JanConnect पर देखें।",
        "share_text_en": f"{p.project_name} | Status: {p.official_status} | Source-backed record on JanConnect.",
    }


@router.get("/share/areas/{entity_id}")
def share_area_summary(entity_id: UUID, db: Session = Depends(get_db)):
    ent = db.get(GeographicEntity, entity_id)
    if ent is None:
        raise HTTPException(status_code=404, detail="Area not found")
    scope = get_descendant_entity_ids(db, ent.id)
    proj_count = (
        db.scalar(
            select(func.count(func.distinct(DevelopmentProject.id)))
            .join(ProjectLocation, ProjectLocation.project_id == DevelopmentProject.id)
            .where(
                ProjectLocation.entity_id.in_(scope),
                DevelopmentProject.publication_state == "PUBLISHED",
            )
        )
        or 0
    )
    return {
        "name_en": ent.name_en,
        "name_hi": ent.name_hi,
        "entity_type": ent.entity_type,
        "published_projects": proj_count,
        "share_path": f"/area/{ent.id}",
        "share_text_hi": f"{ent.name_hi or ent.name_en} ({ent.entity_type}): {proj_count} सत्यापित विकास कार्य JanConnect पर उपलब्ध।",
        "share_text_en": f"{ent.name_en} ({ent.entity_type}): {proj_count} verified development projects on JanConnect.",
    }


@router.get("/analytics/summary")
def privacy_conscious_analytics(db: Session = Depends(get_db)):
    """Aggregate civic & engagement counts without individual tracking or political profiling."""
    return {
        "geography_entities": db.scalar(select(func.count(GeographicEntity.id))) or 0,
        "communities": db.scalar(select(func.count(Community.id))) or 0,
        "published_projects": db.scalar(
            select(func.count(DevelopmentProject.id)).where(DevelopmentProject.publication_state == "PUBLISHED")
        )
        or 0,
        "published_notices": db.scalar(
            select(func.count(GovernmentNotice.id)).where(GovernmentNotice.publication_state == "PUBLISHED")
        )
        or 0,
        "published_tenders": db.scalar(
            select(func.count(Tender.id)).where(Tender.publication_state == "PUBLISHED")
        )
        or 0,
        "published_schemes": db.scalar(
            select(func.count(GovernmentScheme.id)).where(GovernmentScheme.publication_state == "PUBLISHED")
        )
        or 0,
        "area_follows_count": db.scalar(select(func.count(UserLocation.id))) or 0,
        "community_posts_count": db.scalar(
            select(func.count(Post.id)).where(Post.moderation_status == "PUBLISHED")
        )
        or 0,
        "public_demands_count": db.scalar(select(func.count(PublicDemand.id))) or 0,
        "published_citizen_reports_count": db.scalar(
            select(func.count(CitizenReport.id)).where(CitizenReport.review_status == "PUBLISHED")
        )
        or 0,
    }


@router.get("/monetization/slots")
def get_monetization_slots():
    settings = get_settings()
    if not settings.feature_ads_enabled:
        return {
            "ads_enabled": False,
            "slots": [],
            "policy": (
                "Advertisements are disabled during MVP validation. Sponsors can never alter civic records, "
                "verification outcomes, or moderation decisions, and political ads are excluded."
            ),
        }
    return {
        "ads_enabled": True,
        "slots": [],
        "label_required": "Sponsored",
        "political_ads_allowed": False,
    }
