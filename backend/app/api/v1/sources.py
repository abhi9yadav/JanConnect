from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models.ingestion import DataSource

router = APIRouter(prefix="/sources", tags=["sources"])


class DataSourceOut(BaseModel):
    id: UUID
    source_key: str
    name: str
    department: str
    official_url: str
    data_categories: list[str]
    geographic_coverage: str
    access_method: str
    api_available: bool
    auth_required: bool
    expected_frequency_hours: int
    status: str
    last_successful_fetch_at: Optional[datetime] = None
    is_stale: bool = False
    stale_warning: Optional[str] = None

    model_config = {"from_attributes": True}


def compute_freshness(ds: DataSource) -> tuple[bool, Optional[str]]:
    if ds.status in {"MANUAL_IMPORT", "BLOCKED", "DISABLED"}:
        return False, None
    if ds.last_successful_fetch_at is None:
        return True, "No successful fetch recorded yet."
    last_ts = ds.last_successful_fetch_at
    if last_ts.tzinfo is None:
        last_ts = last_ts.replace(tzinfo=timezone.utc)
    age = datetime.now(timezone.utc) - last_ts
    # Allow 1.5x expected interval before flagging stale
    threshold = timedelta(hours=ds.expected_frequency_hours * 1.5)
    if age > threshold:
        return True, (
            f"Data may be stale: last updated {last_ts.date().isoformat()} "
            f"(expected every {ds.expected_frequency_hours}h)."
        )
    return False, None


@router.get("", response_model=list[DataSourceOut])
def list_registered_sources(db: Session = Depends(get_db)):
    rows = list(db.scalars(select(DataSource).order_by(DataSource.source_key)))
    out: list[DataSourceOut] = []
    for ds in rows:
        is_stale, warning = compute_freshness(ds)
        item = DataSourceOut.model_validate(ds)
        item.is_stale = is_stale
        item.stale_warning = warning
        out.append(item)
    return out
