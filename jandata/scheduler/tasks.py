from celery.schedules import crontab

from backend.app.core.database import build_session_factory
from jandata.pipelines.processor import process_staged_records
from jandata.pipelines.runner import run_district_collection, run_source_collection
from jandata.workers.celery_app import celery_app


@celery_app.task(name="jandata.collect_district")
def collect_district_task(district_key: str = "prayagraj", max_pages: int = 3):
    SessionLocal = build_session_factory()
    with SessionLocal() as db:
        results = run_district_collection(db, district_key=district_key, max_pages=max_pages)
        proc = process_staged_records(db, fallback_district_key=district_key)
        db.commit()
    return {"collection": [r.to_dict() for r in results], "processing": proc.to_dict()}


@celery_app.task(name="jandata.collect_source")
def collect_source_task(source_key: str, district_key: str = "prayagraj", max_pages: int = 3):
    SessionLocal = build_session_factory()
    with SessionLocal() as db:
        res = run_source_collection(
            db, source_key=source_key, district_key=district_key, max_pages=max_pages
        )
        proc = process_staged_records(db, fallback_district_key=district_key)
        db.commit()
    return {"collection": res.to_dict(), "processing": proc.to_dict()}


DEFAULT_BEAT_SCHEDULE = {
    "district-announcements-12h": {
        "task": "jandata.collect_source",
        "schedule": crontab(minute=0, hour="*/12"),
        "kwargs": {"source_key": "prayagraj_nic_announcements", "district_key": "prayagraj"},
    },
    "district-tenders-12h": {
        "task": "jandata.collect_source",
        "schedule": crontab(minute=15, hour="*/12"),
        "kwargs": {"source_key": "prayagraj_nic_tenders", "district_key": "prayagraj"},
    },
    "pda-daily": {
        "task": "jandata.collect_source",
        "schedule": crontab(minute=0, hour=5),
        "kwargs": {"source_key": "pda_prayagraj", "district_key": "prayagraj"},
    },
    "past-tenders-weekly": {
        "task": "jandata.collect_source",
        "schedule": crontab(minute=0, hour=2, day_of_week="sun"),
        "kwargs": {"source_key": "prayagraj_nic_past_tenders", "district_key": "prayagraj"},
    },
}
