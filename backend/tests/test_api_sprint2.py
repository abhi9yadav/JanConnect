from pathlib import Path

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.core.database import Base, get_db
from backend.app.main import app
from backend.app.modules.authentication.security import create_access_token, create_user_with_role
from jandata.config_loader import load_district_config
from jandata.pipelines.runner import run_source_collection
from jandata.sources.registry import (
    load_source_registry,
    sync_district_source_configs,
    sync_source_registry,
)
from jandata.storage.bronze import BronzeStorageBackend

HTML_SAMPLE = """
<table>
  <tr><th>Title</th><th>Description</th><th>Start Date</th><th>End Date</th><th>File</th></tr>
  <tr>
    <td>Test Civic Notice</td>
    <td>Public briefing</td>
    <td>01/11/2026</td>
    <td>30/11/2026</td>
    <td><a href="https://cdn.s3waas.gov.in/uploads/2026/11/sample.pdf">View</a></td>
  </tr>
</table>
"""


def test_ingestion_admin_read_endpoints_require_rbac(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("jandata.collectors.base.collector.validate_outbound_url", lambda url, *a, **kw: url)

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=HTML_SAMPLE, headers={"content-type": "text/html"})

    client_http = httpx.Client(transport=httpx.MockTransport(handler))
    bronze = BronzeStorageBackend(local_root=tmp_path / "bronze")

    with TestingSessionLocal() as db:
        sync_source_registry(db, load_source_registry("configs/sources/prayagraj_sources.yaml"))
        sync_district_source_configs(db, load_district_config("configs/districts/prayagraj.yaml"))
        reviewer = create_user_with_role(
            db, email="rev@janconnect.test", password="pw", display_name="Rev", role_name="DATA_REVIEWER"
        )
        citizen = create_user_with_role(
            db, email="cit@janconnect.test", password="pw", display_name="Cit", role_name="CITIZEN"
        )
        reviewer_token = create_access_token(reviewer, ["DATA_REVIEWER"])
        citizen_token = create_access_token(citizen, ["CITIZEN"])
        db.commit()

        run_source_collection(
            db,
            source_key="prayagraj_nic_announcements",
            district_key="prayagraj",
            max_pages=1,
            bronze_backend=bronze,
            http_client=client_http,
        )

    def override_get_db():
        with TestingSessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    api_client = TestClient(app)

    # Unauthenticated and CITIZEN requests must be rejected
    assert api_client.get("/api/v1/admin/ingestion-runs").status_code == 401
    assert (
        api_client.get(
            "/api/v1/admin/ingestion-runs", headers={"Authorization": f"Bearer {citizen_token}"}
        ).status_code
        == 403
    )

    headers = {"Authorization": f"Bearer {reviewer_token}"}
    runs = api_client.get("/api/v1/admin/ingestion-runs", headers=headers)
    assert runs.status_code == 200
    assert len(runs.json()) == 1
    assert runs.json()[0]["status"] == "COMPLETED"

    raw_docs = api_client.get("/api/v1/admin/raw-documents", headers=headers)
    assert raw_docs.status_code == 200
    assert len(raw_docs.json()) == 1

    extracted = api_client.get("/api/v1/admin/extracted-records", headers=headers)
    assert extracted.status_code == 200
    assert len(extracted.json()) == 1
    assert extracted.json()[0]["payload_json"]["title"] == "Test Civic Notice"
    app.dependency_overrides.clear()
