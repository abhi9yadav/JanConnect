from datetime import timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, aliased

from backend.app.core.database import get_db
from backend.app.models.geography import GeographicEntity, GeographicRelationship
from backend.app.models.ingestion import RawDocument
from backend.app.models.community import Community

router = APIRouter(tags=["constituencies"])


@router.get("/constituencies")
def assembly_directory(
    district: str = Query(pattern=r"^[a-z0-9_]+$", max_length=100),
    db: Session = Depends(get_db),
):
    return directory_rows(db, district)


@router.get("/assembly-index")
def assembly_index(db: Session = Depends(get_db)):
    return directory_rows(db, None)["items"]


def directory_rows(db, district):
    area, ac, pc = [aliased(GeographicEntity) for _ in range(3)]
    overlap, parent = [aliased(GeographicRelationship) for _ in range(2)]
    pc_raw, mapping = aliased(RawDocument), aliased(RawDocument)
    query = (
        select(area, ac, pc, RawDocument, pc_raw, Community.id, parent.source_reference)
        .select_from(area)
        .join(overlap, overlap.to_entity_id == area.id)
        .join(ac, ac.id == overlap.from_entity_id)
        .join(parent, parent.from_entity_id == ac.id)
        .join(pc, pc.id == parent.to_entity_id)
        .join(RawDocument, RawDocument.sha256_checksum == ac.metadata_json["sha256"].as_string())
        .join(pc_raw, pc_raw.sha256_checksum == pc.metadata_json["sha256"].as_string())
        .outerjoin(Community, (Community.entity_id == ac.id) & Community.is_active.is_(True))
        .where(
            area.entity_type == "DISTRICT",
            overlap.relationship_type == "ELECTORAL_OVERLAP", overlap.retirement_date.is_(None),
            parent.relationship_type == "CONTAINED_IN", parent.retirement_date.is_(None),
            ac.entity_type == "ASSEMBLY_CONSTITUENCY", pc.entity_type == "PARLIAMENTARY_CONSTITUENCY",
            RawDocument.source_url == ac.source_reference,
            RawDocument.storage_uri != "", ~RawDocument.storage_uri.startswith("dry-run:"),
            pc_raw.source_url == pc.source_reference, pc_raw.storage_uri != "",
            ~pc_raw.storage_uri.startswith("dry-run:"),
            overlap.source_reference == ac.source_reference,
            select(mapping.id).where(mapping.source_url == parent.source_reference,
                                     mapping.storage_uri != "", ~mapping.storage_uri.startswith("dry-run:")).exists(),
            *(unit.is_active.is_(True) for unit in (area, ac, pc)),
            *(unit.verification_status == "VERIFIED" for unit in (area, ac, pc)),
        )
        .order_by(ac.name_en)
    )
    if district:
        query = query.where(area.canonical_key == f"district:{district}")
    items = []
    for area_row, assembly, parliament, raw, pc_doc, community, mapping_url in db.execute(query):
        if (assembly.metadata_json.get("raw_document_id") != str(raw.id) or
                parliament.metadata_json.get("raw_document_id") != str(pc_doc.id)):
            continue
        captured = raw.fetched_at
        if captured.tzinfo is None:
            captured = captured.replace(tzinfo=timezone.utc)
        items.append({
            "id": assembly.id, "code": assembly.external_code, "name": assembly.name_en,
            "name_hi": assembly.name_hi, "community_id": community,
            "district_key": area_row.canonical_key.removeprefix("district:"),
            "district_name": area_row.name_en, "district_hi": area_row.name_hi,
            "mapping_url": mapping_url,
            "parliament": {"id": parliament.id, "code": parliament.external_code, "name": parliament.name_en},
            "source": {"url": raw.source_url, "sha256": raw.sha256_checksum,
                       "captured_at": captured, "updated": assembly.metadata_json.get("source_updated"),
                       "kind": assembly.metadata_json.get("evidence_kind")},
        })
    return {"district": district, "items": items}
