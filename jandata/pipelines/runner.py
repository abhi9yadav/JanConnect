import logging
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Optional

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.models.ingestion import (
    DataSource,
    ExtractedRecord,
    ExtractionEvidence,
    IngestionCheckpoint,
    IngestionJob,
    IngestionRun,
    NormalizationError,
    SourceConfiguration,
)
from jandata.collectors.base.collector import BaseCollector, CollectorContext
from jandata.collectors.district.s3waas_notices import S3WaaSNoticeCollector
from jandata.collectors.municipality.pda_prayagraj import PDAPrayagrajCollector
from jandata.collectors.municipality.prayagraj_mc import PrayagrajMCCollector
from jandata.storage.bronze import BronzeStorageBackend

logger = logging.getLogger("jandata.pipelines.runner")

ADAPTER_REGISTRY: dict[str, type[BaseCollector]] = {
    "district_s3waas_notices": S3WaaSNoticeCollector,
    "development_authority_html": PDAPrayagrajCollector,
    "municipal_corporation_html": PrayagrajMCCollector,
}

NON_AUTOMATED_STATUSES = {"DISABLED", "BLOCKED", "MANUAL_IMPORT"}


@dataclass
class RunSummary:
    source_key: str
    status: str
    run_id: Optional[str] = None
    dry_run: bool = False
    items_discovered: int = 0
    items_fetched: int = 0
    raw_documents_new: int = 0
    raw_documents_duplicate: int = 0
    records_new: int = 0
    records_duplicate: int = 0
    items_failed: int = 0
    error_message: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)


def _upsert_checkpoint(db: Session, source: DataSource, key: str, value: str) -> None:
    cp = db.scalar(select(IngestionCheckpoint).where(IngestionCheckpoint.source_id == source.id))
    if cp is None:
        db.add(
            IngestionCheckpoint(
                source_id=source.id,
                checkpoint_key=key,
                checkpoint_value=value,
            )
        )
    else:
        cp.checkpoint_key = key
        cp.checkpoint_value = value


def run_source_collection(
    db: Session,
    *,
    source_key: str,
    district_key: Optional[str] = None,
    dry_run: bool = False,
    max_pages: int = 3,
    fetch_attachments: bool = False,
    max_attachments: int = 10,
    bronze_backend: Optional[BronzeStorageBackend] = None,
    http_client: Optional[httpx.Client] = None,
) -> RunSummary:
    """Execute discover -> fetch -> bronze -> parse -> normalize -> validate for a single source."""
    settings = get_settings()
    bronze = bronze_backend or BronzeStorageBackend()

    source = db.scalar(select(DataSource).where(DataSource.source_key == source_key))
    if source is None:
        return RunSummary(
            source_key=source_key,
            status="ERROR",
            dry_run=dry_run,
            error_message=f"Unknown source_key: {source_key}",
        )

    if source.status in NON_AUTOMATED_STATUSES:
        return RunSummary(
            source_key=source_key,
            status="SKIPPED",
            dry_run=dry_run,
            error_message=f"Source status is {source.status}; automated collection not permitted.",
        )

    cfg_stmt = select(SourceConfiguration).where(SourceConfiguration.source_id == source.id)
    if district_key:
        cfg_stmt = cfg_stmt.where(SourceConfiguration.district_key == district_key)
    source_cfg = db.scalar(cfg_stmt)

    adapter_name = source_cfg.adapter_name if source_cfg else None
    if not adapter_name:
        return RunSummary(
            source_key=source_key,
            status="SKIPPED",
            dry_run=dry_run,
            error_message="No source configuration adapter bound to this source.",
        )

    collector_cls = ADAPTER_REGISTRY.get(adapter_name)
    if collector_cls is None:
        return RunSummary(
            source_key=source_key,
            status="SKIPPED",
            dry_run=dry_run,
            error_message=f"No collector adapter registered for {adapter_name!r}.",
        )

    collector = collector_cls()
    cp = db.scalar(select(IngestionCheckpoint).where(IngestionCheckpoint.source_id == source.id))

    context = CollectorContext(
        source_key=source.source_key,
        base_url=source_cfg.base_url if source_cfg else source.official_url,
        allowed_domains=settings.allowed_domains_list,
        rate_limit_rps=source_cfg.rate_limit_rps if source_cfg else settings.jandata_default_rate_limit_rps,
        timeout_seconds=source_cfg.timeout_seconds if source_cfg else settings.jandata_default_timeout_seconds,
        max_retries=source_cfg.max_retries if source_cfg else settings.jandata_max_retries,
        max_pages=max_pages,
        fetch_attachments=fetch_attachments,
        dry_run=dry_run,
        checkpoint_value=cp.checkpoint_value if cp else None,
        http_client=http_client,
    )

    now = datetime.now(timezone.utc)
    job = IngestionJob(
        source_id=source.id,
        trigger_type="CLI",
        dry_run=dry_run,
        status="RUNNING",
        triggered_by="system",
    )
    db.add(job)
    db.flush()

    run = IngestionRun(
        job_id=job.id,
        source_id=source.id,
        status="RUNNING",
        started_at=now,
    )
    db.add(run)
    db.flush()

    summary = RunSummary(source_key=source.source_key, status="RUNNING", run_id=str(run.id), dry_run=dry_run)
    attachments_fetched = 0

    try:
        discovered = collector.discover(context)
        summary.items_discovered = len(discovered)

        for item in discovered:
            payload = collector.fetch(item, context)
            summary.items_fetched += 1

            bronze_res = bronze.put_raw_document(
                db,
                source_id=source.id,
                source_key=source.source_key,
                run_id=run.id,
                source_url=payload.final_url,
                content=payload.content,
                content_type=payload.content_type,
                http_status=payload.status_code,
                etag=payload.etag,
                last_modified_header=payload.last_modified,
                dry_run=dry_run,
            )
            if bronze_res.is_duplicate:
                summary.raw_documents_duplicate += 1
            else:
                summary.raw_documents_new += 1

            extracted_rows = collector.parse(payload, item, context)
            for row in extracted_rows:
                candidate = collector.normalize(row, context)
                outcome = collector.validate(candidate, context)
                if not outcome.is_valid:
                    summary.items_failed += 1
                    if not dry_run:
                        db.add(
                            NormalizationError(
                                raw_document_id=bronze_res.raw_document.id,
                                run_id=run.id,
                                stage="VALIDATE",
                                error_code="VALIDATION_FAILED",
                                error_message="; ".join(outcome.errors),
                                raw_snippet=candidate.title[:300],
                            )
                        )
                    continue

                if fetch_attachments and attachments_fetched < max_attachments:
                    for att_url in candidate.payload.get("attachment_urls", [])[:2]:
                        if attachments_fetched >= max_attachments:
                            break
                        try:
                            att_payload = collector.request_with_retry(att_url, context)
                            att_res = bronze.put_raw_document(
                                db,
                                source_id=source.id,
                                source_key=source.source_key,
                                run_id=run.id,
                                source_url=att_payload.final_url,
                                content=att_payload.content,
                                content_type=att_payload.content_type,
                                http_status=att_payload.status_code,
                                etag=att_payload.etag,
                                last_modified_header=att_payload.last_modified,
                                dry_run=dry_run,
                            )
                            attachments_fetched += 1
                            if att_res.is_duplicate:
                                summary.raw_documents_duplicate += 1
                            else:
                                summary.raw_documents_new += 1
                        except Exception as att_exc:
                            logger.warning("Attachment fetch failed %s: %s", att_url, att_exc)

                existing_rec = db.scalar(
                    select(ExtractedRecord).where(
                        ExtractedRecord.source_id == source.id,
                        ExtractedRecord.dedup_fingerprint == candidate.dedup_fingerprint,
                    )
                )
                if existing_rec is not None:
                    summary.records_duplicate += 1
                    continue

                summary.records_new += 1
                if not dry_run:
                    rec = ExtractedRecord(
                        raw_document_id=bronze_res.raw_document.id,
                        source_id=source.id,
                        record_type=candidate.record_type,
                        external_reference=candidate.external_reference,
                        extractor_name=collector.adapter_name,
                        extractor_version="0.1.0",
                        extraction_confidence=candidate.confidence,
                        payload_json=candidate.payload,
                        publication_state="PENDING_REVIEW" if outcome.needs_review else "STAGED",
                        dedup_fingerprint=candidate.dedup_fingerprint,
                    )
                    db.add(rec)
                    db.flush()
                    for ev in candidate.evidence:
                        db.add(
                            ExtractionEvidence(
                                extracted_record_id=rec.id,
                                raw_document_id=bronze_res.raw_document.id,
                                field_name=ev["field_name"],
                                page_number=ev.get("page_number"),
                                excerpt_text=ev["excerpt_text"],
                                source_url=ev["source_url"],
                            )
                        )

        done_ts = datetime.now(timezone.utc)
        summary.status = "COMPLETED"
        if dry_run:
            db.rollback()
            return summary

        run.status = "COMPLETED"
        run.finished_at = done_ts
        run.items_discovered = summary.items_discovered
        run.items_fetched = summary.items_fetched
        run.items_normalized = summary.records_new
        run.items_failed = summary.items_failed
        job.status = "COMPLETED"
        source.last_successful_fetch_at = done_ts
        source.last_error_message = None
        if source.status in {"AUTOMATION_APPROVED", "ACCESS_VERIFIED", "DEGRADED"}:
            source.status = "ACTIVE"
        _upsert_checkpoint(db, source, "last_run_utc", done_ts.isoformat())
        db.commit()
        return summary

    except Exception as exc:
        logger.exception("Collection failed for source %s: %s", source_key, exc)
        err_ts = datetime.now(timezone.utc)
        summary.status = "FAILED"
        summary.error_message = f"{type(exc).__name__}: {exc}"

        if dry_run:
            db.rollback()
            return summary

        run.status = "FAILED"
        run.finished_at = err_ts
        run.items_discovered = summary.items_discovered
        run.items_fetched = summary.items_fetched
        run.items_normalized = summary.records_new
        run.items_failed = summary.items_failed + 1
        run.error_summary = summary.error_message
        job.status = "FAILED"
        source.last_failure_at = err_ts
        source.last_error_message = summary.error_message
        if source.status == "ACTIVE":
            source.status = "DEGRADED"
        db.add(
            NormalizationError(
                run_id=run.id,
                stage="COLLECT",
                error_code=type(exc).__name__,
                error_message=str(exc),
            )
        )
        db.commit()
        return summary


def run_district_collection(
    db: Session,
    *,
    district_key: str,
    dry_run: bool = False,
    max_pages: int = 2,
    fetch_attachments: bool = False,
    bronze_backend: Optional[BronzeStorageBackend] = None,
    http_client: Optional[httpx.Client] = None,
) -> list[RunSummary]:
    """Run all enabled collector-backed sources for a district, isolating per-source failures."""
    cfgs = list(
        db.scalars(
            select(SourceConfiguration).where(
                SourceConfiguration.district_key == district_key,
                SourceConfiguration.enabled.is_(True),
            )
        )
    )
    results: list[RunSummary] = []
    for cfg in cfgs:
        if cfg.adapter_name not in ADAPTER_REGISTRY:
            continue
        source = db.get(DataSource, cfg.source_id)
        if source is None:
            continue
        res = run_source_collection(
            db,
            source_key=source.source_key,
            district_key=district_key,
            dry_run=dry_run,
            max_pages=max_pages,
            fetch_attachments=fetch_attachments,
            bronze_backend=bronze_backend,
            http_client=http_client,
        )
        results.append(res)
    return results
