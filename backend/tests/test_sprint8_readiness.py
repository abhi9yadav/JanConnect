import sqlite3
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from click.testing import CliRunner
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.core.database import Base, get_db
from backend.app.core.rate_limit import rate_limiter
from backend.app.main import app
from backend.app.models.civic import DevelopmentProject
from backend.app.models.ingestion import DataSource
from jandata.workers.celery_app import celery_app
from scripts.backup_db import cli as backup_cli


def test_readiness_freshness_security_ratelimit_and_celery_schedule(tmp_path: Path):
    rate_limiter.reset()
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    with TestingSessionLocal() as db:
        now = datetime.now(timezone.utc)
        db.add_all(
            [
                DataSource(
                    source_key="fresh_src",
                    name="Fresh Source",
                    department="Dept",
                    official_url="https://prayagraj.nic.in",
                    data_categories=["NOTICES"],
                    geographic_coverage="Prayagraj",
                    access_method="HTML_LIST",
                    expected_frequency_hours=24,
                    status="ACTIVE",
                    last_successful_fetch_at=now - timedelta(hours=2),
                ),
                DataSource(
                    source_key="stale_src",
                    name="Stale Source",
                    department="Dept",
                    official_url="https://prayagraj.nic.in",
                    data_categories=["TENDERS"],
                    geographic_coverage="Prayagraj",
                    access_method="HTML_LIST",
                    expected_frequency_hours=24,
                    status="ACTIVE",
                    last_successful_fetch_at=now - timedelta(hours=72),
                ),
            ]
        )
        db.add(
            DevelopmentProject(
                project_name="Verified Civic Bridge",
                category="ROADS",
                official_status="IN_PROGRESS",
                publication_state="PUBLISHED",
                source_references=[{"source_url": "https://prayagraj.nic.in/bridge"}],
            )
        )
        db.commit()

    def override_get_db():
        with TestingSessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    # 1. Liveness & DB readiness checks
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/health/ready").json() == {"status": "ready", "database": "ok"}

    # 2. Stale data detection
    sources = {s["source_key"]: s for s in client.get("/api/v1/sources").json()}
    assert sources["fresh_src"]["is_stale"] is False
    assert sources["stale_src"]["is_stale"] is True
    assert "stale" in sources["stale_src"]["stale_warning"].lower()

    # 3. SQL injection resilience + basic latency sanity check
    t0 = time.perf_counter()
    sqli_resp = client.get("/api/v1/projects", params={"q": "'; DROP TABLE development_projects; --"})
    assert sqli_resp.status_code == 200
    assert sqli_resp.json() == []
    assert client.get("/api/v1/projects").json()[0]["project_name"] == "Verified Civic Bridge"
    assert (time.perf_counter() - t0) < 1.0

    # 4. Rate limiting triggers 429 on rapid repeated login attempts
    for _ in range(20):
        client.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "wrong"})
    limited = client.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "wrong"})
    assert limited.status_code == 429

    # 5. Celery Beat schedule configured
    assert "district-announcements-12h" in celery_app.conf.beat_schedule

    app.dependency_overrides.clear()


def test_backup_and_restore_roundtrip(tmp_path: Path):
    src_db = tmp_path / "source.db"
    with sqlite3.connect(src_db) as conn:
        conn.execute("CREATE TABLE civic_test (id INTEGER PRIMARY KEY, label TEXT)")
        conn.execute("INSERT INTO civic_test (label) VALUES ('Prayagraj Pilot')")
        conn.commit()

    runner = CliRunner()
    backup_dir = tmp_path / "backups"
    res = runner.invoke(
        backup_cli,
        ["backup", "--database-url", f"sqlite:///{src_db.as_posix()}", "--out-dir", str(backup_dir)],
    )
    assert res.exit_code == 0

    backups = list(backup_dir.glob("*.sqlite"))
    assert len(backups) == 1

    restored_db = tmp_path / "restored.db"
    res2 = runner.invoke(
        backup_cli,
        ["restore", "--backup-file", str(backups[0]), "--target-url", f"sqlite:///{restored_db.as_posix()}"],
    )
    assert res2.exit_code == 0

    with sqlite3.connect(restored_db) as conn:
        row = conn.execute("SELECT label FROM civic_test").fetchone()
        assert row == ("Prayagraj Pilot",)
