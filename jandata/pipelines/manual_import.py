import csv
import io
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Optional
from uuid import UUID

from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.civic import (
    DevelopmentProject,
    GovernmentNotice,
    GovernmentScheme,
    NoticeLocation,
    ProjectLocation,
    SchemeLocation,
    Tender,
)
from backend.app.models.ingestion import DataSource, ExtractedRecord, RawDocument
from backend.app.models.verification import AuditLog, ReviewTask
from jandata.collectors.base.collector import build_dedup_fingerprint
from jandata.geolocation.resolver import GeographyMentionResolver
from jandata.normalizers.civic_fields import (
    classify_project_category,
    normalize_date_flexible,
    normalize_financial_year,
)
from jandata.parsers.pdf_parser import PDFParseError, extract_pdf_text
from jandata.storage.bronze import BronzeStorageBackend


@dataclass
class ManualImportPreview:
    raw_document_id: Optional[str]
    filename: str
    file_format: str
    record_type: str
    confirmed: bool
    total_rows: int = 0
    valid_rows: int = 0
    invalid_rows: list[dict[str, Any]] = field(default_factory=list)
    duplicate_rows: list[dict[str, Any]] = field(default_factory=list)
    imported_count: int = 0
    preview_items: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _ensure_manual_source(db: Session) -> DataSource:
    src = db.scalar(select(DataSource).where(DataSource.source_key == "manual_authorized_import"))
    if src is None:
        src = DataSource(
            source_key="manual_authorized_import",
            name="Authorized Manual CSV/Excel/PDF Import",
            department="JanData Verification Team",
            official_url="https://janconnect.local/admin/imports",
            data_categories=["PROJECTS", "NOTICES", "TENDERS", "SCHEMES"],
            geographic_coverage="Configured Districts",
            access_method="MANUAL_UPLOAD",
            api_available=False,
            auth_required=True,
            expected_frequency_hours=168,
            status="ACTIVE",
        )
        db.add(src)
        db.flush()
    return src


def _parse_decimal(val: Any) -> Optional[Decimal]:
    if val is None or str(val).strip() == "":
        return None
    try:
        return Decimal(str(val).replace(",", "").strip())
    except InvalidOperation:
        return None


def _parse_tabular_rows(file_bytes: bytes, ext: str) -> list[dict[str, Any]]:
    if ext == ".csv":
        text = file_bytes.decode("utf-8-sig", errors="replace")
        reader = csv.DictReader(io.StringIO(text))
        return [
            {str(k).strip().lower(): (str(v).strip() if v is not None else "") for k, v in row.items() if k}
            for row in reader
        ]
    if ext in {".xlsx", ".xlsm"}:
        wb = load_workbook(io.BytesIO(file_bytes), read_only=True, data_only=True)
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
        wb.close()
        if not rows:
            return []
        headers = [str(h or "").strip().lower() for h in rows[0]]
        parsed: list[dict[str, Any]] = []
        for r in rows[1:]:
            if not any(cell is not None and str(cell).strip() for cell in r):
                continue
            item = {}
            for idx, h in enumerate(headers):
                if not h:
                    continue
                val = r[idx] if idx < len(r) else ""
                item[h] = str(val).strip() if val is not None else ""
            parsed.append(item)
        return parsed
    raise ValueError(f"Unsupported tabular extension: {ext}")


def process_manual_import(
    db: Session,
    *,
    filename: str,
    file_bytes: bytes,
    record_type: str,
    actor_id: Optional[UUID],
    actor_role: Optional[str],
    confirm: bool = False,
    fallback_district_key: str = "prayagraj",
    bronze_backend: Optional[BronzeStorageBackend] = None,
) -> ManualImportPreview:
    """Validate, detect duplicates, store Bronze evidence, and optionally stage manual uploads."""
    ext = Path(filename).suffix.lower()
    rtype = record_type.upper()
    if rtype not in {"DEVELOPMENT_PROJECT", "GOVERNMENT_NOTICE", "TENDER", "GOVERNMENT_SCHEME"}:
        raise ValueError(f"Unsupported record_type: {record_type}")

    preview = ManualImportPreview(
        raw_document_id=None,
        filename=filename,
        file_format=ext.lstrip(".") or "unknown",
        record_type=rtype,
        confirmed=confirm,
    )

    rows: list[dict[str, Any]] = []
    if ext in {".csv", ".xlsx", ".xlsm"}:
        rows = _parse_tabular_rows(file_bytes, ext)
    elif ext == ".pdf":
        try:
            pdf_res = extract_pdf_text(file_bytes)
        except PDFParseError as exc:
            preview.invalid_rows.append({"row": 1, "error": str(exc)})
            return preview
        rows = [
            {
                "title": Path(filename).stem.replace("_", " "),
                "description": pdf_res.full_text[:4000] or "Scanned PDF pending OCR",
                "source_url": f"manual://{filename}",
                "requires_ocr": pdf_res.ocr_pending,
            }
        ]
    else:
        raise ValueError("Supported manual import formats: .csv, .xlsx, .pdf")

    preview.total_rows = len(rows)
    src = _ensure_manual_source(db)
    bronze = bronze_backend or BronzeStorageBackend()
    ct_map = {
        ".csv": "text/csv",
        ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ".pdf": "application/pdf",
    }
    bronze_res = bronze.put_raw_document(
        db,
        source_id=src.id,
        source_key=src.source_key,
        run_id=None,
        source_url=f"manual-upload://{filename}",
        content=file_bytes,
        content_type=ct_map.get(ext, "application/octet-stream"),
        http_status=200,
        original_filename=filename,
        dry_run=not confirm,
    )
    if confirm:
        preview.raw_document_id = str(bronze_res.raw_document.id)

    resolver = GeographyMentionResolver(db)
    valid_payloads: list[dict[str, Any]] = []

    for idx, row in enumerate(rows, start=1):
        title = (row.get("title") or row.get("name") or row.get("project_name") or "").strip()
        source_url = (row.get("source_url") or row.get("official_url") or f"manual://{filename}#row={idx}").strip()
        if not title:
            preview.invalid_rows.append({"row": idx, "error": "Missing required 'title' or 'name'"})
            continue

        fp = build_dedup_fingerprint("manual", rtype, title, row.get("external_reference") or source_url)
        existing_rec = db.scalar(
            select(ExtractedRecord).where(ExtractedRecord.dedup_fingerprint == fp)
        )
        if existing_rec is not None:
            preview.duplicate_rows.append({"row": idx, "title": title, "existing_id": str(existing_rec.id)})
            continue

        preview.valid_rows += 1
        item = {
            "row": idx,
            "title": title,
            "title_hi": row.get("title_hi") or row.get("name_hi") or None,
            "description": row.get("description") or row.get("summary") or None,
            "department": row.get("department") or None,
            "category": (row.get("category") or "").upper() or classify_project_category(title),
            "external_reference": row.get("external_reference") or row.get("nit_number") or None,
            "financial_year": normalize_financial_year(row.get("financial_year") or title),
            "published_date": normalize_date_flexible(row.get("published_date")),
            "sanctioned_amount_inr": str(_parse_decimal(row.get("sanctioned_amount_inr"))) if _parse_decimal(row.get("sanctioned_amount_inr")) is not None else None,
            "tender_value_inr": str(_parse_decimal(row.get("tender_value_inr"))) if _parse_decimal(row.get("tender_value_inr")) is not None else None,
            "benefits_text": row.get("benefits_text") or None,
            "application_process": row.get("application_process") or None,
            "official_application_url": row.get("official_application_url") or None,
            "required_documents": [d.strip() for d in (row.get("required_documents") or "").split("|") if d.strip()],
            "source_url": source_url,
            "location_text": row.get("location") or title,
            "requires_ocr": bool(row.get("requires_ocr", False)),
            "dedup_fingerprint": fp,
        }
        valid_payloads.append(item)
        if len(preview.preview_items) < 25:
            preview.preview_items.append(item)

    if not confirm:
        db.rollback()
        return preview

    for item in valid_payloads:
        rec = ExtractedRecord(
            raw_document_id=bronze_res.raw_document.id,
            source_id=src.id,
            record_type=rtype,
            external_reference=item["external_reference"],
            extractor_name="manual_import",
            extractor_version="0.1.0",
            extraction_confidence=1.0 if not item["requires_ocr"] else 0.5,
            payload_json=item,
            publication_state="PROCESSED",
            dedup_fingerprint=item["dedup_fingerprint"],
        )
        db.add(rec)
        db.flush()

        geo_matches, _ = resolver.resolve_text(
            f"{item['title']} {item['location_text']}",
            fallback_district_key=fallback_district_key,
        )

        if rtype == "GOVERNMENT_SCHEME":
            scheme = GovernmentScheme(
                external_reference=item["external_reference"],
                name=item["title"][:500],
                name_hi=item["title_hi"],
                department=item["department"],
                category=item["category"],
                summary=item["description"],
                benefits_text=item["benefits_text"],
                required_documents=item["required_documents"],
                application_process=item["application_process"],
                official_application_url=item["official_application_url"],
                publication_state="PENDING_REVIEW",
                source_references=[{"source_url": item["source_url"], "raw_document_id": str(bronze_res.raw_document.id)}],
            )
            db.add(scheme)
            db.flush()
            for gm in geo_matches:
                db.add(SchemeLocation(scheme_id=scheme.id, entity_id=gm.entity_id))
            db.add(
                ReviewTask(
                    target_type="GOVERNMENT_SCHEME",
                    target_id=scheme.id,
                    reason="MANUAL_IMPORT_VERIFICATION",
                    status="PENDING",
                    notes=f"Manual import from {filename}",
                )
            )
        elif rtype == "GOVERNMENT_NOTICE":
            notice = GovernmentNotice(
                source_id=src.id,
                raw_document_id=bronze_res.raw_document.id,
                external_reference=item["external_reference"],
                notice_type="ANNOUNCEMENT",
                title=item["title"][:600],
                title_hi=item["title_hi"],
                description=item["description"],
                department=item["department"],
                source_url=item["source_url"],
                publication_state="PENDING_REVIEW",
            )
            db.add(notice)
            db.flush()
            for gm in geo_matches:
                db.add(NoticeLocation(notice_id=notice.id, entity_id=gm.entity_id))
            db.add(
                ReviewTask(
                    target_type="GOVERNMENT_NOTICE",
                    target_id=notice.id,
                    reason="MANUAL_IMPORT_VERIFICATION",
                    status="PENDING",
                    notes=f"Manual import from {filename}",
                )
            )
        elif rtype == "TENDER":
            tender = Tender(
                source_id=src.id,
                raw_document_id=bronze_res.raw_document.id,
                nit_number=item["external_reference"],
                title=item["title"][:600],
                department=item["department"],
                estimated_value_inr=_parse_decimal(item["tender_value_inr"]),
                source_url=item["source_url"],
                publication_state="PENDING_REVIEW",
            )
            db.add(tender)
            db.flush()
            db.add(
                ReviewTask(
                    target_type="TENDER",
                    target_id=tender.id,
                    reason="MANUAL_IMPORT_VERIFICATION",
                    status="PENDING",
                    notes=f"Manual import from {filename}",
                )
            )
        else:
            proj = DevelopmentProject(
                external_project_reference=item["external_reference"],
                project_name=item["title"][:500],
                project_name_hi=item["title_hi"],
                description=item["description"],
                category=item["category"],
                department=item["department"],
                financial_year=item["financial_year"],
                sanctioned_amount=_parse_decimal(item["sanctioned_amount_inr"]),
                tender_value=_parse_decimal(item["tender_value_inr"]),
                official_status="UNKNOWN",
                provenance_label="OFFICIAL_SOURCE",
                verification_status="UNVERIFIED",
                publication_state="PENDING_REVIEW",
                source_references=[{"source_url": item["source_url"], "raw_document_id": str(bronze_res.raw_document.id)}],
            )
            db.add(proj)
            db.flush()
            for gm in geo_matches:
                db.add(ProjectLocation(project_id=proj.id, entity_id=gm.entity_id, certainty=gm.certainty))
            db.add(
                ReviewTask(
                    target_type="DEVELOPMENT_PROJECT",
                    target_id=proj.id,
                    reason="MANUAL_IMPORT_VERIFICATION",
                    status="PENDING",
                    notes=f"Manual import from {filename}",
                )
            )

        preview.imported_count += 1

    db.add(
        AuditLog(
            actor_id=actor_id,
            actor_role=actor_role,
            action="MANUAL_IMPORT_CONFIRMED",
            target_type="RAW_DOCUMENT",
            target_id=bronze_res.raw_document.id,
            details_json={
                "filename": filename,
                "record_type": rtype,
                "imported_count": preview.imported_count,
            },
        )
    )
    db.commit()
    return preview


def rollback_manual_import(
    db: Session,
    *,
    raw_document_id: UUID,
    actor_id: Optional[UUID],
    actor_role: Optional[str],
    reason: str = "Manual import rollback",
) -> dict[str, int]:
    """Retract all canonical/extracted records linked to a manual raw_document_id."""
    counts = {"projects": 0, "notices": 0, "tenders": 0, "schemes": 0, "extracted": 0}
    raw_id_str = str(raw_document_id)

    for rec in db.scalars(select(ExtractedRecord).where(ExtractedRecord.raw_document_id == raw_document_id)):
        rec.publication_state = "RETRACTED"
        counts["extracted"] += 1

    for notice in db.scalars(select(GovernmentNotice).where(GovernmentNotice.raw_document_id == raw_document_id)):
        notice.publication_state = "RETRACTED"
        counts["notices"] += 1

    for tender in db.scalars(select(Tender).where(Tender.raw_document_id == raw_document_id)):
        tender.publication_state = "RETRACTED"
        counts["tenders"] += 1

    for proj in db.scalars(select(DevelopmentProject)):
        if any(ref.get("raw_document_id") == raw_id_str for ref in (proj.source_references or [])):
            proj.publication_state = "RETRACTED"
            counts["projects"] += 1

    for scheme in db.scalars(select(GovernmentScheme)):
        if any(ref.get("raw_document_id") == raw_id_str for ref in (scheme.source_references or [])):
            scheme.publication_state = "RETRACTED"
            counts["schemes"] += 1

    db.add(
        AuditLog(
            actor_id=actor_id,
            actor_role=actor_role,
            action="MANUAL_IMPORT_ROLLBACK",
            target_type="RAW_DOCUMENT",
            target_id=raw_document_id,
            details_json={"reason": reason, "retracted_counts": counts},
        )
    )
    db.commit()
    return counts
