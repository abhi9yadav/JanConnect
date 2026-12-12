"""Transactional import of reviewed state directories and historical result extracts."""
import argparse
import json
import re
from pathlib import Path

import yaml
from sqlalchemy import select

from backend.app.core.database import Base, build_session_factory
from backend.app.models.geography import GeographicEntity
from backend.app.models.civic import GovernmentScheme
from backend.app.models.ingestion import ExtractedRecord, RawDocument
from jandata.collectors.district.assembly import reviewed_extract
from jandata.config_loader import DistrictSourceBinding, load_district_config
from jandata.geolocation.importer import (
    GeoAliasInput, GeoEntityInput, GeographicMasterImporter, GeoRelationshipInput, slugify_geo,
)
from jandata.sources.registry import SourceRegistryEntry, sync_source_registry


def table(content, count):
    rows = [line.split("|") for line in content.decode("utf-8-sig").splitlines()]
    if len(rows) != count or any(re.search(r"[<>\\\x00]", field) for row in rows for field in row):
        raise ValueError("Invalid extract or row count")
    return rows


def validate(ac_rows, pc_rows, results, config):
    seats, pcs, parents, candidates = {}, {}, {}, {}
    corrections = {}
    for key in config.get("district_configs", []):
        if not re.fullmatch(r"[a-z0-9_]+", key):
            raise ValueError("Invalid district key")
        cfg = load_district_config(Path(__file__).resolve().parents[2] / "configs/districts" / f"{key}.yaml")
        if cfg.district.state != config["state"] or not cfg.geography.assembly_reference:
            raise ValueError("Invalid district reconciliation reference")
        for number in cfg.geography.confirmed_assembly_codes:
            if str(number) in corrections:
                raise ValueError("Conflicting district review")
            corrections[str(number)] = cfg.district.name
    for district, label, district_hi, name_hi in ac_rows:
        code, name = label.split("-", 1)
        district = corrections.get(code, district)
        if code in seats or not all((name.strip(), district, name_hi, district_hi)):
            raise ValueError("Invalid or repeated assembly")
        seats[code] = (district, district_hi, re.sub(r" \(S[CT]\)$", "", name.strip()),
                       name_hi.split("(")[0].strip())
    for label, codes in pc_rows:
        pc, name = label.split("-", 1)
        if pc in pcs or not name.strip():
            raise ValueError("Duplicate or empty parliamentary seat")
        pcs[pc] = name.strip()
        for code in codes.split(","):
            if code in parents:
                raise ValueError("Conflicting parliamentary mapping")
            parents[code] = pc
    if (set(seats) != {str(i+1) for i in range(len(ac_rows))} or set(seats) != set(parents)
            or set(pcs) != {str(i+1) for i in range(len(pc_rows))}
            or len({row[0] for row in seats.values()}) != config["district_count"]):
        raise ValueError("Incomplete geography")
    for code, serial, name, party, general, postal, total in results:
        key = (code, serial)
        if (key in candidates or not name.strip() or not serial.isdigit() or int(serial) < 1
                or not all(x.isdigit() for x in [general, postal, total])
                or int(general) + int(postal) != int(total)):
            raise ValueError(f"Invalid election result {key}")
        candidates[key] = dict(name=name, party=party or None, votes=int(total))
    if {k[0] for k in candidates} != set(seats):
        raise ValueError("Results must cover the directory")
    return seats, pcs, parents, candidates


def import_state(db, config, storage=None, dry_run=False):
    state, country = config["state"], config["country"]
    bindings = [DistrictSourceBinding.model_validate(s) for s in config["sources"]]
    sync_source_registry(db, [SourceRegistryEntry(
        source_key=s.id, name=s.id.replace("_", " ").title(),
        department="Department of Financial Services" if s.adapter == "national_schemes" else "Election Commission of India",
        official_url=s.base_url, geographic_coverage="India" if s.adapter == "national_schemes" else state,
        access_method="MANUAL_UPLOAD",
        status="MANUAL_IMPORT", data_categories=[s.adapter.upper()],
    ) for s in bindings])
    inputs = {s.adapter: reviewed_extract(db, s, table, dry_run, storage) for s in bindings}
    ac_rows, gaz = inputs["assembly_directory"]
    pc_rows, order = inputs["parliament_directory"]
    results, report = inputs["assembly_results"]
    seats, pcs, parents, candidates = validate(ac_rows, pc_rows, results, config)
    summary = dict(assemblies=len(seats), parliamentary=len(pcs), results=len(candidates))
    if dry_run:
        return summary
    if "national_schemes" in inputs:
        rows, raw = inputs["national_schemes"]
        binding = next(b for b in bindings if b.adapter == "national_schemes")
        for (name,), (category, name_hi) in zip(rows, binding.config["labels"], strict=True):
            ref = f"national:{binding.id}:{name}"
            if db.scalar(select(GovernmentScheme).where(GovernmentScheme.external_reference == ref)):
                continue
            db.add(GovernmentScheme(
                external_reference=ref, name=name, name_hi=name_hi, category=category,
                department="Department of Financial Services", publication_state="PUBLISHED",
                last_reviewed_at=raw.fetched_at, source_references=[dict(
                    raw_document_id=str(raw.id), source_url=raw.source_url, sha256=raw.sha256_checksum,
                    captured_at=raw.fetched_at.isoformat(),
                )],
            ))
    prefix = f"eci:{slugify_geo(country)}:{slugify_geo(state)}"
    state_key = f"state:{slugify_geo(state)}"
    country_key = f"country:{slugify_geo(country)}"
    entities, edges = {}, set()
    existing = {e.canonical_key: e for e in db.scalars(select(GeographicEntity).where(
        GeographicEntity.entity_type.in_(["COUNTRY", "STATE", "DISTRICT",
                                           "ASSEMBLY_CONSTITUENCY", "PARLIAMENTARY_CONSTITUENCY"])))}
    importer = GeographicMasterImporter(db, True)

    def entity(key, kind, name, raw, code=None, hi=None):
        if key in entities:
            return
        evidence = {"raw_document_id": str(raw.id), "sha256": raw.sha256_checksum,
                    "evidence_kind": "table_extract",
                    "source_updated": config["gazette_date"] if raw is gaz else None}
        current = existing.get(key)
        if current:
            if (current.entity_type != kind or not current.is_active or current.verification_status != "VERIFIED"
                    or (code and code != current.external_code)):
                raise ValueError(f"Reconcile existing geography before import: {key}")
            if kind == "ASSEMBLY_CONSTITUENCY":
                importer.ensure_community(current)
            if hi and not current.name_hi:
                current.name_hi = hi
            if current.name_en != name:
                importer.ensure_alias(current, GeoAliasInput(name, source_reference=raw.source_url))
        else:
            entities[key] = GeoEntityInput(key, kind, name, "ECI", raw.source_url, name_hi=hi,
                                           external_code=code, metadata_json=evidence)

    entity(country_key, "COUNTRY", country, gaz)
    entity(state_key, "STATE", state, gaz)
    edges.add((state_key, country_key, "ADMINISTRATIVE_PARENT", gaz.source_url))
    district_keys = {}
    for code, (district, hi, name, name_hi) in seats.items():
        district_key = slugify_geo(district).replace("-", "_")
        district_keys[code] = district_key
        dk = "district:" + district_key
        ac, pc = f"{prefix}:ac:{code}", f"{prefix}:pc:{parents[code]}"
        entity(dk, "DISTRICT", district, gaz, hi=hi)
        entity(ac, "ASSEMBLY_CONSTITUENCY", name, gaz, code, name_hi)
        entity(pc, "PARLIAMENTARY_CONSTITUENCY", pcs[parents[code]], order, parents[code])
        edges.update([(dk, state_key, "ADMINISTRATIVE_PARENT", gaz.source_url),
                      (ac, dk, "ELECTORAL_OVERLAP", gaz.source_url),
                      (pc, dk, "ELECTORAL_OVERLAP", order.source_url),
                      (ac, pc, "CONTAINED_IN", order.source_url)])
    counts = importer.import_batch(list(entities.values()), [GeoRelationshipInput(*edge) for edge in sorted(edges)])
    prior = db.scalars(select(ExtractedRecord).where(
        ExtractedRecord.source_id == report.source_id,
        ExtractedRecord.record_type == "ASSEMBLY_RESULT")).all()
    previous_hash = next(b.config.get("prior_sha256") for b in bindings if b.adapter == "assembly_results")
    previous = {record.external_reference: record for record in prior}
    if len(previous) != len(prior):
        raise ValueError("Duplicate previous candidate references")
    added = 0
    for (code, serial), fields in candidates.items():
        ref = f"{prefix}:{config['election_year']}:{code}:{serial}"
        payload = dict(**fields, district=district_keys[code], code=code, year=config["election_year"])
        record = previous.pop(ref, None)
        if record:
            if record.payload_json != payload:
                raise ValueError("Changed candidate requires review")
            if record.raw_document_id != report.id:
                old = db.get(RawDocument, record.raw_document_id)
                if old.sha256_checksum != previous_hash or old.source_url != report.source_url:
                    raise ValueError("Unrecognized previous snapshot")
                # The earlier evidence remains immutable. Rebind only identical rows.
                record.raw_document_id = report.id
            continue
        added += 1
        db.add(ExtractedRecord(
            raw_document_id=report.id, source_id=report.source_id, record_type="ASSEMBLY_RESULT",
            publication_state="PUBLISHED", external_reference=ref, extractor_name="reviewed_state_results",
            extractor_version="2", payload_json=payload,
        ))
    if previous:
        raise ValueError("Missing previous result rows require review")
    db.flush()
    return dict(**summary, added_results=added, added_entities=counts.entities_created)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    with build_session_factory()() as session:
        Base.metadata.create_all(session.get_bind())
        info = import_state(session, yaml.safe_load(args.config.read_text("utf8")), dry_run=args.dry_run)
        if not args.dry_run:
            session.commit()
        print(json.dumps(info))
