from datetime import timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.v1.constituencies import assembly_directory
from backend.app.core.database import get_db
from backend.app.models.ingestion import DataSource, ExtractedRecord, RawDocument

router = APIRouter(tags=["elections"])


@router.get("/elections")
def elections(district: str = Query(pattern=r"^[a-z0-9_]+$", max_length=100),
              db: Session = Depends(get_db)):
    directory = assembly_directory(district, db)
    assemblies = {item["code"]: item for item in directory["items"]}
    seats = {str(item["parliament"]["id"]): item["parliament"] for item in directory["items"]}
    records = db.execute(select(ExtractedRecord, RawDocument)
        .join(RawDocument, RawDocument.id == ExtractedRecord.raw_document_id)
        .join(DataSource, DataSource.id == RawDocument.source_id)
        .where(ExtractedRecord.record_type.in_(["PC_EXPENDITURE_REGISTER", "ASSEMBLY_RESULT",
                                                "UP_MLA", "UP_AFFIDAVIT"]),
               ExtractedRecord.publication_state == "PUBLISHED",
               ExtractedRecord.source_id == DataSource.id,
               ExtractedRecord.payload_json["district"].as_string() == district,
               DataSource.status == "MANUAL_IMPORT", DataSource.official_url == RawDocument.source_url,
               RawDocument.storage_uri != "", ~RawDocument.storage_uri.startswith("dry-run:")))
    records = records.all()
    candidates, members, disclosures = [], {}, {}
    for record, raw in records:
        if record.record_type not in ("UP_MLA", "UP_AFFIDAVIT"):
            continue
        data = record.payload_json
        if data["code"] not in assemblies or record.extractor_name != "reviewed_up_csv":
            continue
        captured = raw.fetched_at
        evidence = dict(**data, source_url=raw.source_url, sha256=raw.sha256_checksum,
                        captured_at=captured if captured.tzinfo else captured.replace(tzinfo=timezone.utc))
        if record.record_type == "UP_MLA":
            members[data["code"]] = evidence
        else:
            disclosures[record.external_reference] = evidence
    for record, raw in records:
        if record.record_type not in ("ASSEMBLY_RESULT", "PC_EXPENDITURE_REGISTER"):
            continue
        data = record.payload_json
        assembly = record.record_type == "ASSEMBLY_RESULT"
        seat = assemblies.get(data.get("code"))
        if (assembly and not seat) or (not assembly and data["pc_id"] not in seats):
            continue
        captured = raw.fetched_at
        candidates.append(dict(
            id=record.id, name=data["name"], party=data["party"], year=data["year"],
            parliament=seat["parliament"] if assembly else seats[data["pc_id"]], source_url=raw.source_url,
            source_updated=data.get("source_updated"), sha256=raw.sha256_checksum,
            captured_at=captured if captured.tzinfo else captured.replace(tzinfo=timezone.utc),
            register_id=f"{raw.id}-{seat['code']}" if assembly else str(raw.id),
            kind="ASSEMBLY_RESULT" if assembly else "LOK_SABHA_EXPENDITURE",
            votes=data.get("votes"), assembly_code=data.get("code"),
            affidavit=disclosures.get(record.external_reference) if assembly else None,
            assembly_name=seat["name"] if assembly else None,
        ))
    return {**directory, "members": members, "candidates": sorted(candidates, key=lambda c: c["name"])}


@router.get("/candidates/{candidate_id}")
def profile(candidate_id: UUID, district: str = Query(pattern=r"^[a-z0-9_]+$", max_length=100),
            db: Session = Depends(get_db)):
    for item in elections(district, db)["candidates"]:
        if item["id"] == candidate_id:
            return item
    raise HTTPException(404, "Candidate unavailable")
