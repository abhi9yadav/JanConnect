import json
from pathlib import Path
from typing import Optional

import click
from sqlalchemy import desc, select

from backend.app.core.database import Base, build_engine, build_session_factory
from backend.app.models.ingestion import DataSource, IngestionRun
from backend.app.modules.authentication.security import create_user_with_role
from jandata.collectors.district.geography_html import (
    build_base_hierarchy_from_config,
    fetch_district_portal_geography,
)
from jandata.collectors.lgd.csv_importer import parse_lgd_csv
from jandata.collectors.district.assembly import import_table
from jandata.collectors.district.candidates import import_register
from jandata.config_loader import load_district_config
from jandata.geolocation.importer import GeographicMasterImporter
from jandata.pipelines.processor import process_staged_records
from jandata.sources.registry import (
    load_source_registry,
    sync_district_source_configs,
    sync_source_registry,
)


@click.group()
def cli() -> None:
    """JanData Engine CLI for district onboarding, source registry, and ingestion."""


@cli.group()
def district() -> None:
    """District configuration validation and onboarding commands."""


@district.command("validate")
@click.option("--config", "config_path", required=True, type=click.Path(exists=True))
def validate_district(config_path: str) -> None:
    """Validate a district YAML configuration file."""
    cfg = load_district_config(config_path)
    click.echo(
        json.dumps(
            {
                "valid": True,
                "district_key": cfg.district.key,
                "name": cfg.district.name,
                "state": cfg.district.state,
                "aliases": cfg.district.aliases,
                "sources_count": len(cfg.sources),
                "enabled_sources": [s.id for s in cfg.sources if s.enabled],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


@district.command("onboard")
@click.option("--config", "config_path", required=True, type=click.Path(exists=True))
@click.option(
    "--registry",
    "registry_path",
    default=None,
    show_default=True,
    type=click.Path(),
)
@click.option("--lgd-csv", default=None, type=click.Path(exists=True), help="Authorized LGD CSV file")
@click.option(
    "--live-portal/--no-live-portal",
    default=False,
    help="Fetch verified geography tables from district NIC portal",
)
@click.option(
    "--include-villages/--no-include-villages",
    default=False,
    help="Also fetch village tables per tehsil when --live-portal is set",
)
@click.option("--dry-run", is_flag=True, default=False, help="Preview without committing DB writes")
def onboard_district(
    config_path: str,
    registry_path: Optional[str],
    lgd_csv: Optional[str],
    live_portal: bool,
    include_villages: bool,
    dry_run: bool,
) -> None:
    """Onboard a district: sync sources, import geography, and generate communities."""
    cfg = load_district_config(config_path)
    engine = build_engine()
    Base.metadata.create_all(bind=engine)
    SessionLocal = build_session_factory()

    with SessionLocal() as db:
        reg_result = {"created": 0, "updated": 0}
        registry_path = registry_path or f"configs/sources/{cfg.district.key}_sources.yaml"
        if Path(registry_path).exists():
            entries = load_source_registry(registry_path)
            reg_result = sync_source_registry(db, entries)
        bind_result = sync_district_source_configs(db, cfg)

        entities, rels = build_base_hierarchy_from_config(cfg, str(config_path))
        for binding in cfg.sources:
            if binding.adapter == "reviewed_assembly_table":
                reviewed, edges = import_table(db, cfg, binding, dry_run)
                entities.extend(reviewed)
                rels.extend(edges)

        if lgd_csv:
            csv_ents, csv_rels = parse_lgd_csv(lgd_csv, source_reference=f"LGD CSV: {lgd_csv}")
            entities.extend(csv_ents)
            rels.extend(csv_rels)

        if live_portal:
            portal_src = next(
                (s for s in cfg.sources if s.id == cfg.geography.portal_geography_source and s.enabled),
                None,
            )
            if portal_src is not None:
                p_ents, p_rels = fetch_district_portal_geography(
                    cfg, portal_src.base_url, include_villages=include_villages
                )
                entities.extend(p_ents)
                rels.extend(p_rels)

        importer = GeographicMasterImporter(
            db, auto_create_communities=cfg.geography.auto_create_communities
        )
        geo_summary = importer.import_batch(entities, rels)
        added = sum(import_register(db, cfg, source, dry_run)
                    for source in cfg.sources if source.adapter == "reviewed_candidate_register")

        if dry_run:
            db.rollback()
        else:
            db.commit()

        click.echo(
            json.dumps(
                {
                    "district_key": cfg.district.key,
                    "dry_run": dry_run,
                    "source_registry": reg_result,
                    "district_source_bindings": bind_result,
                    "candidate_records_added": added,
                    "geography": {
                        "entities_created": geo_summary.entities_created,
                        "entities_updated": geo_summary.entities_updated,
                        "aliases_added": geo_summary.aliases_added,
                        "identifiers_added": geo_summary.identifiers_added,
                        "relationships_created": geo_summary.relationships_created,
                        "communities_created": geo_summary.communities_created,
                    },
                },
                ensure_ascii=False,
                indent=2,
            )
        )


@cli.group()
def sources() -> None:
    """Source registry management commands."""


@sources.command("sync")
@click.option("--registry", required=True, type=click.Path(exists=True))
def sync_sources(registry: str) -> None:
    """Sync source registry YAML into the data_sources table."""
    entries = load_source_registry(registry)
    engine = build_engine()
    Base.metadata.create_all(bind=engine)
    SessionLocal = build_session_factory()
    with SessionLocal() as db:
        res = sync_source_registry(db, entries)
        db.commit()
    click.echo(json.dumps(res, indent=2))


@sources.command("list")
def list_sources() -> None:
    """List registered data sources and their operational states."""
    SessionLocal = build_session_factory()
    with SessionLocal() as db:
        rows = db.scalars(select(DataSource).order_by(DataSource.source_key)).all()
        click.echo(
            json.dumps(
                [
                    {
                        "source_key": r.source_key,
                        "name": r.name,
                        "access_method": r.access_method,
                        "status": r.status,
                        "official_url": r.official_url,
                    }
                    for r in rows
                ],
                ensure_ascii=False,
                indent=2,
            )
        )


@cli.group()
def ingest() -> None:
    """Run Bronze/Silver data collection and inspect ingestion runs."""


@ingest.command("run")
@click.option("--district", "district_key", default="prayagraj", show_default=True)
@click.option("--source", "source_key", default=None, help="Run a single source_key")
@click.option("--max-pages", default=2, show_default=True, type=int)
@click.option("--fetch-pdfs", is_flag=True, default=False, help="Download attachment PDFs into Bronze")
@click.option("--dry-run", is_flag=True, default=False, help="Run without writing DB/Bronze files")
def run_ingest(
    district_key: str,
    source_key: Optional[str],
    max_pages: int,
    fetch_pdfs: bool,
    dry_run: bool,
) -> None:
    """Run JanData collection for one source or all enabled sources in a district."""
    from jandata.pipelines.runner import run_district_collection, run_source_collection

    engine = build_engine()
    Base.metadata.create_all(bind=engine)
    SessionLocal = build_session_factory()

    with SessionLocal() as db:
        if source_key:
            res = run_source_collection(
                db,
                source_key=source_key,
                district_key=district_key,
                dry_run=dry_run,
                max_pages=max_pages,
                fetch_attachments=fetch_pdfs,
            )
            output = [res.to_dict()]
        else:
            results = run_district_collection(
                db,
                district_key=district_key,
                dry_run=dry_run,
                max_pages=max_pages,
                fetch_attachments=fetch_pdfs,
            )
            output = [r.to_dict() for r in results]

    click.echo(json.dumps(output, ensure_ascii=False, indent=2))


@ingest.command("process")
@click.option("--district", "district_key", default="prayagraj", show_default=True)
@click.option("--limit", default=500, show_default=True, type=int)
@click.option("--dry-run", is_flag=True, default=False)
def process_ingest(district_key: str, limit: int, dry_run: bool) -> None:
    """Process staged Silver records into canonical projects, notices, tenders, and review tasks."""
    engine = build_engine()
    Base.metadata.create_all(bind=engine)
    SessionLocal = build_session_factory()
    with SessionLocal() as db:
        summary = process_staged_records(db, fallback_district_key=district_key, limit=limit)
        if dry_run:
            db.rollback()
        else:
            db.commit()
    click.echo(json.dumps(summary.to_dict(), ensure_ascii=False, indent=2))


@ingest.command("runs")
@click.option("--limit", default=15, show_default=True, type=int)
def list_ingest_runs(limit: int) -> None:
    """List recent ingestion runs."""
    SessionLocal = build_session_factory()
    with SessionLocal() as db:
        rows = db.scalars(
            select(IngestionRun).order_by(desc(IngestionRun.started_at)).limit(limit)
        ).all()
        click.echo(
            json.dumps(
                [
                    {
                        "id": str(r.id),
                        "source_id": str(r.source_id),
                        "status": r.status,
                        "started_at": r.started_at.isoformat(),
                        "finished_at": r.finished_at.isoformat() if r.finished_at else None,
                        "items_discovered": r.items_discovered,
                        "items_fetched": r.items_fetched,
                        "items_normalized": r.items_normalized,
                        "items_failed": r.items_failed,
                        "error_summary": r.error_summary,
                    }
                    for r in rows
                ],
                ensure_ascii=False,
                indent=2,
            )
        )


@cli.group()
def admin() -> None:
    """Administrative user and verification management commands."""


@admin.command("create-user")
@click.option("--email", required=True)
@click.option("--password", required=True)
@click.option("--name", "display_name", default="JanData Admin", show_default=True)
@click.option("--role", default="SUPER_ADMIN", show_default=True)
def create_admin_user(email: str, password: str, display_name: str, role: str) -> None:
    """Create or update an administrative/reviewer user with an RBAC role."""
    engine = build_engine()
    Base.metadata.create_all(bind=engine)
    SessionLocal = build_session_factory()
    with SessionLocal() as db:
        user = create_user_with_role(
            db,
            email=email,
            password=password,
            display_name=display_name,
            role_name=role,
        )
        db.commit()
        click.echo(json.dumps({"id": str(user.id), "email": user.email, "role": role.upper()}, indent=2))


if __name__ == "__main__":
    cli()
