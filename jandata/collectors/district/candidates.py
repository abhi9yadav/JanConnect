"""Reviewed historical parliamentary expenditure registers, separate from nominations."""
import csv
import io
import re

from sqlalchemy import select
from sqlalchemy.orm import aliased

from backend.app.models.geography import GeographicEntity, GeographicRelationship
from backend.app.models.ingestion import ExtractedRecord
from jandata.collectors.district.assembly import reviewed_extract


def parse_register(content, expected_count):
    rows = []
    for index, row in enumerate(csv.reader(io.StringIO(content.decode("utf-8-sig")), delimiter="|"), 1):
        if len(row) != 3 or row[0].strip() != str(index):
            raise ValueError("Invalid candidate register sequence")
        pair = tuple(value.strip() for value in row[1:])
        if pair in rows or not all(re.fullmatch(r"[A-Za-z][A-Za-z .()&'-]{0,199}", v) for v in pair):
            raise ValueError("Invalid or duplicate candidate entry")
        rows.append(pair)
    if not rows or len(rows) != expected_count:
        raise ValueError("Incomplete candidate register")
    return rows


def import_register(db, cfg, binding, dry_run=False, storage=None):
    spec = binding.config
    area = aliased(GeographicEntity)
    pc = db.scalars(select(GeographicEntity)
        .join(GeographicRelationship, GeographicRelationship.from_entity_id == GeographicEntity.id)
        .join(area, GeographicRelationship.to_entity_id == area.id)
        .where(area.canonical_key == f"district:{cfg.district.key}",
               GeographicRelationship.relationship_type == "ELECTORAL_OVERLAP",
               GeographicRelationship.retirement_date.is_(None),
               GeographicEntity.entity_type == "PARLIAMENTARY_CONSTITUENCY",
               GeographicEntity.is_active.is_(True), GeographicEntity.verification_status == "VERIFIED",
               GeographicEntity.external_code == spec["parliamentary_code"])).one()
    rows, raw = reviewed_extract(db, binding, parse_register, dry_run, storage)
    if dry_run:
        return 0
    existing = db.scalars(select(ExtractedRecord).where(
        ExtractedRecord.source_id == raw.source_id,
        ExtractedRecord.record_type == "PC_EXPENDITURE_REGISTER")).all()
    if existing:
        if len(existing) != len(rows) or any(r.raw_document_id != raw.id or
                r.payload_json["pc_id"] != str(pc.id) or
                r.payload_json["year"] != spec["election_year"] for r in existing):
            raise ValueError("Changed register requires reconciliation")
        return 0
    for n, (name, party) in enumerate(rows, 1):
        db.add(ExtractedRecord(
            raw_document_id=raw.id, source_id=raw.source_id,
            record_type="PC_EXPENDITURE_REGISTER", publication_state="PUBLISHED",
            external_reference=f"{binding.id}:{n}", extractor_name=binding.adapter,
            extractor_version="1", payload_json=dict(
                pc_id=str(pc.id), year=spec["election_year"], name=name, party=party,
                source_updated=spec["source_updated"], district=cfg.district.key),
        ))
    db.flush()
    return len(rows)
