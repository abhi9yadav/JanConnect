from enum import Enum
from pathlib import Path
from typing import Optional

import yaml
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.ingestion import DataSource, SourceConfiguration
from jandata.config_loader import DistrictConfig


class SourceStatus(str, Enum):
    DISCOVERED = "DISCOVERED"
    ACCESS_VERIFIED = "ACCESS_VERIFIED"
    AUTOMATION_APPROVED = "AUTOMATION_APPROVED"
    ACTIVE = "ACTIVE"
    DEGRADED = "DEGRADED"
    MANUAL_IMPORT = "MANUAL_IMPORT"
    BLOCKED = "BLOCKED"
    DISABLED = "DISABLED"


class AccessMethod(str, Enum):
    REST_API = "REST_API"
    CSV_DOWNLOAD = "CSV_DOWNLOAD"
    EXCEL_DOWNLOAD = "EXCEL_DOWNLOAD"
    HTML_LIST = "HTML_LIST"
    HTML_DETAIL = "HTML_DETAIL"
    PDF_DOCUMENT = "PDF_DOCUMENT"
    RSS_FEED = "RSS_FEED"
    MANUAL_UPLOAD = "MANUAL_UPLOAD"


class SourceRegistryEntry(BaseModel):
    source_key: str = Field(..., min_length=2, max_length=128)
    name: str
    department: str
    official_url: str
    data_categories: list[str] = Field(default_factory=list)
    geographic_coverage: str
    access_method: AccessMethod
    api_available: bool = False
    auth_required: bool = False
    licensing_conditions: Optional[str] = None
    automation_restrictions: Optional[str] = None
    pagination_method: Optional[str] = None
    data_freshness_notes: Optional[str] = None
    expected_frequency_hours: int = Field(default=24, ge=1)
    status: SourceStatus = SourceStatus.DISCOVERED


class SourceRegistryFile(BaseModel):
    sources: list[SourceRegistryEntry]


def load_source_registry(path: str | Path) -> list[SourceRegistryEntry]:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Source registry file not found: {p}")
    data = yaml.safe_load(p.read_text(encoding="utf-8"))
    parsed = SourceRegistryFile.model_validate(data)
    return parsed.sources


def sync_source_registry(db: Session, entries: list[SourceRegistryEntry]) -> dict[str, int]:
    created = 0
    updated = 0
    for entry in entries:
        existing = db.scalar(select(DataSource).where(DataSource.source_key == entry.source_key))
        if existing is None:
            db.add(
                DataSource(
                    source_key=entry.source_key,
                    name=entry.name,
                    department=entry.department,
                    official_url=entry.official_url,
                    data_categories=entry.data_categories,
                    geographic_coverage=entry.geographic_coverage,
                    access_method=entry.access_method.value,
                    api_available=entry.api_available,
                    auth_required=entry.auth_required,
                    licensing_conditions=entry.licensing_conditions,
                    automation_restrictions=entry.automation_restrictions,
                    pagination_method=entry.pagination_method,
                    data_freshness_notes=entry.data_freshness_notes,
                    expected_frequency_hours=entry.expected_frequency_hours,
                    status=entry.status.value,
                )
            )
            created += 1
        else:
            existing.name = entry.name
            existing.department = entry.department
            existing.official_url = entry.official_url
            existing.data_categories = entry.data_categories
            existing.geographic_coverage = entry.geographic_coverage
            existing.access_method = entry.access_method.value
            existing.api_available = entry.api_available
            existing.auth_required = entry.auth_required
            existing.licensing_conditions = entry.licensing_conditions
            existing.automation_restrictions = entry.automation_restrictions
            existing.pagination_method = entry.pagination_method
            existing.data_freshness_notes = entry.data_freshness_notes
            existing.expected_frequency_hours = entry.expected_frequency_hours
            existing.status = entry.status.value
            updated += 1
    db.flush()
    return {"created": created, "updated": updated}


def sync_district_source_configs(db: Session, district_cfg: DistrictConfig) -> dict[str, int]:
    bound = 0
    skipped = 0
    for src in district_cfg.sources:
        ds = db.scalar(select(DataSource).where(DataSource.source_key == src.id))
        if ds is None:
            skipped += 1
            continue
        cfg = db.scalar(
            select(SourceConfiguration).where(
                SourceConfiguration.source_id == ds.id,
                SourceConfiguration.district_key == district_cfg.district.key,
            )
        )
        if cfg is None:
            db.add(
                SourceConfiguration(
                    source_id=ds.id,
                    district_key=district_cfg.district.key,
                    adapter_name=src.adapter,
                    base_url=src.base_url,
                    rate_limit_rps=src.rate_limit_rps,
                    timeout_seconds=src.timeout_seconds,
                    max_retries=src.max_retries,
                    enabled=src.enabled,
                    schedule_cron=src.schedule_cron,
                    config_json=src.config,
                )
            )
        else:
            cfg.adapter_name = src.adapter
            cfg.base_url = src.base_url
            cfg.rate_limit_rps = src.rate_limit_rps
            cfg.timeout_seconds = src.timeout_seconds
            cfg.max_retries = src.max_retries
            cfg.enabled = src.enabled
            cfg.schedule_cron = src.schedule_cron
            cfg.config_json = src.config
        bound += 1
    db.flush()
    return {"bound": bound, "skipped": skipped}
