"""Offline, operator-reviewed UP Assembly extracts. No network access."""
import argparse
import csv
import io
import re
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from sqlalchemy import select

from backend.app.core.database import build_session_factory
from backend.app.models.ingestion import DataSource, ExtractedRecord
from jandata.storage.bronze import BronzeStorageBackend, compute_sha256

HEADERS = {
    "MLA": ["code", "as_of", "name", "party"],
    "AFFIDAVIT": ["code", "as_of", "reference", "name", "education", "assets", "liabilities", "cases"],
}
HOSTS = {
    "MLA": {"upvidhansabhaproceedings.gov.in", "www.upvidhansabhaproceedings.gov.in"},
    "AFFIDAVIT": {"affidavit.eci.gov.in", "www.eci.gov.in", "ceouttarpradesh.nic.in"},
}


def parse(content, kind, url, digest):
    if compute_sha256(content) != digest:
        raise ValueError("Reviewed checksum mismatch")
    link = urlsplit(url)
    if link.scheme != "https" or link.netloc not in HOSTS[kind] or not link.path.startswith("/"):
        raise ValueError("Unexpected official source")
    reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")), strict=True)
    if reader.fieldnames != HEADERS[kind]:
        raise ValueError("Unexpected CSV header")
    rows = {}
    for item in reader:
        if None in item or any(v is None or len(v) > 255 or re.search(r"[<>\x00-\x1f]", v) for v in item.values()):
            raise ValueError("Invalid column")
        row = {k: v.strip() or None for k, v in item.items()}
        when = date.fromisoformat(row["as_of"] or "")
        if when > datetime.now(timezone.utc).date() or not row["name"] or not row["code"]:
            raise ValueError("Invalid date or identity")
        row["as_of"] = when.isoformat()
        key = row["code"]
        if kind == "AFFIDAVIT":
            key = row["reference"]
            for field in ["assets", "liabilities"]:
                amount = row[field]
                if amount and not re.fullmatch(r"(?:0|[1-9][0-9]{0,15})\.[0-9]{2}", amount):
                    raise ValueError("Use exact INR with two decimal places")
            if row["cases"] is not None:
                if not re.fullmatch(r"[0-9]{1,6}", row["cases"]):
                    raise ValueError("Invalid case count")
                row["cases"] = int(row["cases"])
            if all(row[k] is None for k in ("assets", "liabilities", "cases", "education")):
                raise ValueError("Empty disclosure")
        if not key or key in rows:
            raise ValueError("Missing or duplicate identity")
        rows[key] = row
    if not rows:
        raise ValueError("No rows")
    return rows


def publish(db, content, kind, url, digest, storage):
    rows = parse(content, kind, url, digest)
    results = db.scalars(select(ExtractedRecord).where(
        ExtractedRecord.record_type == "ASSEMBLY_RESULT",
        ExtractedRecord.publication_state == "PUBLISHED",
        ExtractedRecord.external_reference.startswith("eci:india:uttar-pradesh:"),
    )).all()
    by_ref = {r.external_reference: r.payload_json for r in results}
    districts = {r.payload_json["code"]: r.payload_json["district"] for r in results}
    for key, row in rows.items():
        if row["code"] not in districts:
            raise ValueError("Unknown assembly")
        row["district"] = districts[row["code"]]
        if kind == "AFFIDAVIT":
            result = by_ref.get(key)
            if not result or (result["code"], result["name"]) != (row["code"], row["name"]):
                raise ValueError("Candidate mismatch")
    record_type = "UP_" + kind
    existing = db.scalars(select(ExtractedRecord).where(
        ExtractedRecord.record_type == record_type, ExtractedRecord.publication_state == "PUBLISHED"))
    for old in existing:
        key = old.external_reference
        if key not in rows:
            continue
        if old.payload_json == rows[key]:
            del rows[key]
        elif old.payload_json["as_of"] >= rows[key]["as_of"]:
            raise ValueError("Conflicting or older evidence")
        else:
            old.publication_state = "SUPERSEDED"
    if not rows:
        return 0
    source_key = record_type.lower() + "_" + compute_sha256(url.encode())[:24]
    src = db.scalar(select(DataSource).where(DataSource.source_key == source_key))
    if src and src.official_url != url:
        raise ValueError("Source registry conflict")
    if not src:
        src = DataSource(source_key=source_key, name=record_type, department=urlsplit(url).hostname,
                         official_url=url, geographic_coverage="Uttar Pradesh",
                         access_method="MANUAL_IMPORT", status="MANUAL_IMPORT")
        db.add(src)
        db.flush()
    raw = storage.put_raw_document(db, source_id=src.id, source_key=source_key, run_id=None,
        source_url=url, content=content, content_type="text/csv", http_status=None,
        original_filename=record_type + ".csv").raw_document
    for key, row in rows.items():
        db.add(ExtractedRecord(raw_document_id=raw.id, source_id=src.id, record_type=record_type,
            publication_state="PUBLISHED", external_reference=key, extractor_name="reviewed_up_csv",
            extractor_version="1", payload_json=row))
    db.flush()
    return len(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("kind", choices=HEADERS)
    parser.add_argument("file", type=Path)
    parser.add_argument("source_url")
    parser.add_argument("reviewed_sha256")
    args = parser.parse_args()
    with build_session_factory().begin() as session:
        print(publish(session, args.file.read_bytes(), args.kind, args.source_url,
                      args.reviewed_sha256.lower(), BronzeStorageBackend()))
