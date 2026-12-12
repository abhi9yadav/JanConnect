"""Import reviewed district table extracts without fetching external URLs."""
import csv
import io
import re
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select

from backend.app.models.geography import GeographicEntity
from backend.app.models.ingestion import DataSource
from jandata.geolocation.importer import (
    GeoAliasInput, GeoEntityInput, GeoRelationshipInput, slugify_geo,
)
from jandata.storage.bronze import BronzeStorageBackend, compute_sha256


def seat(value):
    match = re.fullmatch(r"([1-9]\d{0,4})\s*-\s*([A-Za-z][A-Za-z .()'-]{0,199})", value.strip())
    if not match:
        raise ValueError("Invalid constituency number or name")
    return match.groups()


def parse_table(content, expected_count):
    rows = {}
    names = {}
    for n, row in enumerate(csv.reader(io.StringIO(content.decode("utf-8-sig")), delimiter="|"), 1):
        if len(row) != 3 or row[0].strip() != str(n):
            raise ValueError("Invalid column count or row order")
        ac, assembly = seat(row[1])
        pc, parliament = seat(row[2])
        if ac in rows or names.setdefault(pc, parliament) != parliament:
            raise ValueError("Duplicate assembly or conflicting parliamentary name")
        rows[ac] = (assembly, pc, parliament)
    if not rows or len(rows) != expected_count:
        raise ValueError("Incomplete table")
    return rows


def reviewed_extract(db, binding, parser, dry_run=False, storage=None):
    spec = binding.config or {}
    path = Path(spec["file"])
    if path.stat().st_size > 1_000_000 or not re.fullmatch(r"[a-z0-9_]+", binding.id):
        raise ValueError("Invalid file size or source key")
    content = path.read_bytes()
    if compute_sha256(content) != spec["sha256"]:
        raise ValueError("Table checksum changed. Review before importing.")
    rows = parser(content, spec["expected_count"])
    captured = datetime.fromisoformat(spec["captured_at"].replace("Z", "+00:00"))
    if not captured.tzinfo or captured > datetime.now(timezone.utc):
        raise ValueError("Invalid capture time")
    source = db.scalar(select(DataSource).where(
        DataSource.source_key == binding.id, DataSource.status == "MANUAL_IMPORT",
        DataSource.official_url == binding.base_url,
    ))
    if not source:
        raise ValueError("Missing or mismatched manual source registration")
    result = (storage or BronzeStorageBackend()).put_raw_document(
        db, source_id=source.id, source_key=binding.id, run_id=None,
        source_url=binding.base_url, content=content, content_type="text/plain",
        http_status=None, original_filename=path.name, dry_run=dry_run,
    )
    raw = result.raw_document
    if not result.is_duplicate:
        raw.fetched_at = captured.astimezone(timezone.utc)
    if raw.source_url != binding.base_url:
        raise ValueError("Evidence source mismatch")
    if raw.storage_uri.startswith("file://"):
        if compute_sha256(Path(raw.storage_uri[7:]).read_bytes()) != spec["sha256"]:
            raise ValueError("Stored evidence checksum mismatch")
    return rows, raw


def import_table(db, cfg, binding, dry_run=False, storage=None):
    spec = binding.config
    rows, raw = reviewed_extract(db, binding, parse_table, dry_run, storage)
    evidence = dict(raw_document_id=str(raw.id), sha256=spec["sha256"],
                    source_updated=spec.get("source_updated"), evidence_kind="table_extract")
    prefix = f"eci:{slugify_geo(cfg.district.country)}:{slugify_geo(cfg.district.state)}"
    district = f"district:{cfg.district.key}"
    entities, edges = {}, []
    url = binding.base_url
    for ac, (assembly, pc, parliament) in rows.items():
        a, p = f"{prefix}:ac:{ac}", f"{prefix}:pc:{pc}"
        for key, kind, code, name in [(a, "ASSEMBLY", ac, assembly),
                                      (p, "PARLIAMENTARY", pc, parliament)]:
            if key in entities:
                continue
            existing = db.scalar(select(GeographicEntity).where(GeographicEntity.canonical_key == key))
            if existing and (existing.name_en != name or not existing.is_active or
                             existing.verification_status != "VERIFIED" or
                             (existing.metadata_json or {}).get("sha256") != spec["sha256"]):
                raise ValueError(f"Existing geography requires reconciliation: {key}")
            entities[key] = GeoEntityInput(
                key, kind + "_CONSTITUENCY", name, "DISTRICT_PORTAL", url,
                external_code=code, metadata_json=evidence,
            )
            edges.append(GeoRelationshipInput(key, district, "ELECTORAL_OVERLAP", url))
        for alias in spec.get("aliases", {}).get(ac, []):
            entities[a].aliases.append(GeoAliasInput(alias, source_reference=spec["alias_source"]))
        edges.append(GeoRelationshipInput(a, p, "CONTAINED_IN", url))
    return list(entities.values()), edges
