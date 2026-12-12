from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models.civic import (
    DevelopmentProject,
    GovernmentNotice,
    GovernmentScheme,
    NoticeLocation,
    ProjectLocation,
    SchemeLocation,
)
from backend.app.models.geography import GeographicEntity, GeographicRelationship
from backend.app.models.ingestion import DataSource
from jandata.geolocation.importer import get_descendant_entity_ids, search_geographic_entities

router = APIRouter(prefix="/geography", tags=["geography"])


class GeographicEntityOut(BaseModel):
    id: UUID
    canonical_key: str
    entity_type: str
    name_en: str
    name_hi: Optional[str] = None
    external_authority: str
    external_code: Optional[str] = None
    lgd_code: Optional[str] = None
    source_reference: str
    verification_status: str

    model_config = {"from_attributes": True}


class GeographicRelationshipOut(BaseModel):
    id: UUID
    from_entity_id: UUID
    to_entity_id: UUID
    relationship_type: str
    confidence: float
    source_reference: str

    model_config = {"from_attributes": True}


@router.get("/states", response_model=list[GeographicEntityOut])
def list_states(db: Session = Depends(get_db)):
    return list(
        db.scalars(
            select(GeographicEntity)
            .where(GeographicEntity.entity_type == "STATE")
            .order_by(GeographicEntity.name_en)
        )
    )


@router.get("/districts", response_model=list[GeographicEntityOut])
def list_districts(db: Session = Depends(get_db)):
    return list(
        db.scalars(
            select(GeographicEntity)
            .where(GeographicEntity.entity_type == "DISTRICT")
            .order_by(GeographicEntity.name_en)
        )
    )


@router.get("/entities", response_model=list[GeographicEntityOut])
def list_entities(
    entity_type: Optional[str] = None,
    parent_id: Optional[UUID] = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(GeographicEntity)
    if entity_type:
        stmt = stmt.where(GeographicEntity.entity_type == entity_type.upper())
    if parent_id is not None:
        stmt = stmt.join(
            GeographicRelationship, GeographicRelationship.from_entity_id == GeographicEntity.id
        ).where(GeographicRelationship.to_entity_id == parent_id)
    return list(
        db.scalars(stmt.distinct().order_by(GeographicEntity.name_en).offset(offset).limit(limit))
    )


@router.get("/search", response_model=list[GeographicEntityOut])
def search_geography(
    q: str = Query(..., min_length=1, max_length=120),
    entity_type: Optional[str] = None,
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return search_geographic_entities(db, q, entity_type=entity_type, limit=limit)


@router.get("/{entity_id}", response_model=GeographicEntityOut)
def get_geography_entity(entity_id: UUID, db: Session = Depends(get_db)):
    entity = db.get(GeographicEntity, entity_id)
    if entity is None:
        raise HTTPException(status_code=404, detail="Geographic entity not found")
    return entity


@router.get("/{entity_id}/relationships", response_model=list[GeographicRelationshipOut])
def get_geography_relationships(entity_id: UUID, db: Session = Depends(get_db)):
    entity = db.get(GeographicEntity, entity_id)
    if entity is None:
        raise HTTPException(status_code=404, detail="Geographic entity not found")
    return list(
        db.scalars(
            select(GeographicRelationship).where(
                (GeographicRelationship.from_entity_id == entity_id)
                | (GeographicRelationship.to_entity_id == entity_id)
            )
        )
    )


@router.get("/{entity_id}/dashboard")
def get_geography_dashboard(entity_id: UUID, db: Session = Depends(get_db)):
    entity = db.get(GeographicEntity, entity_id)
    if entity is None:
        raise HTTPException(status_code=404, detail="Geographic entity not found")

    scope_ids = get_descendant_entity_ids(db, entity_id)

    published_projects_count = (
        db.scalar(
            select(func.count(func.distinct(DevelopmentProject.id)))
            .join(ProjectLocation, ProjectLocation.project_id == DevelopmentProject.id)
            .where(
                ProjectLocation.entity_id.in_(scope_ids),
                DevelopmentProject.publication_state == "PUBLISHED",
            )
        )
        or 0
    )
    published_notices_count = (
        db.scalar(
            select(func.count(func.distinct(GovernmentNotice.id)))
            .join(NoticeLocation, NoticeLocation.notice_id == GovernmentNotice.id)
            .where(
                NoticeLocation.entity_id.in_(scope_ids),
                GovernmentNotice.publication_state == "PUBLISHED",
            )
        )
        or 0
    )
    published_schemes_count = (
        db.scalar(
            select(func.count(func.distinct(GovernmentScheme.id)))
            .join(SchemeLocation, SchemeLocation.scheme_id == GovernmentScheme.id)
            .where(
                SchemeLocation.entity_id.in_(scope_ids),
                GovernmentScheme.publication_state == "PUBLISHED",
            )
        )
        or 0
    )
    last_sync = db.scalar(select(func.max(DataSource.last_successful_fetch_at)))

    rels = list(
        db.scalars(
            select(GeographicRelationship).where(
                (GeographicRelationship.from_entity_id == entity_id)
                | (GeographicRelationship.to_entity_id == entity_id)
            )
        )
    )
    related_ids = {
        r.to_entity_id if r.from_entity_id == entity_id else r.from_entity_id
        for r in rels
    }
    related_map = (
        {
            e.id: e
            for e in db.scalars(select(GeographicEntity).where(GeographicEntity.id.in_(related_ids)))
        }
        if related_ids
        else {}
    )
    parents = []
    children = []
    overlaps = []
    for r in rels:
        if r.from_entity_id == entity_id:
            other = related_map.get(r.to_entity_id)
            if other is None:
                continue
            item = {
                "id": str(other.id),
                "name_en": other.name_en,
                "name_hi": other.name_hi,
                "entity_type": other.entity_type,
                "relationship_type": r.relationship_type,
            }
            if r.relationship_type == "ELECTORAL_OVERLAP":
                overlaps.append(item)
            else:
                parents.append(item)
        else:
            other = related_map.get(r.from_entity_id)
            if other is None:
                continue
            item = {
                "id": str(other.id),
                "name_en": other.name_en,
                "name_hi": other.name_hi,
                "entity_type": other.entity_type,
                "relationship_type": r.relationship_type,
            }
            if r.relationship_type == "ELECTORAL_OVERLAP":
                overlaps.append(item)
            else:
                children.append(item)

    return {
        "entity": GeographicEntityOut.model_validate(entity),
        "relationships": {
            "parents": parents,
            "children": children[:50],
            "children_total": len(children),
            "electoral_overlaps": overlaps,
        },
        "counts": {
            "published_projects": published_projects_count,
            "published_notices": published_notices_count,
            "published_schemes": published_schemes_count,
        },
        "data_coverage": {
            "last_successful_sync_utc": last_sync.isoformat() if last_sync else None,
            "expenditure_scope_note": (
                "Aggregate area expenditure is not computed automatically when project financial records are incomplete."
            ),
        },
    }
