import io
from pathlib import Path

import httpx
from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.core.database import Base, get_db
from backend.app.main import app
from backend.app.models.geography import GeographicEntity
from backend.app.modules.authentication.security import create_user_with_role
from jandata.collectors.lgd.csv_importer import parse_lgd_csv
from jandata.config_loader import load_district_config
from jandata.geolocation.importer import GeographicMasterImporter
from jandata.pipelines.processor import process_staged_records
from jandata.pipelines.runner import run_source_collection
from jandata.sources.registry import (
    load_source_registry,
    sync_district_source_configs,
    sync_source_registry,
)
from jandata.storage.bronze import BronzeStorageBackend

E2E_TENDER_HTML = """
<table>
  <tr><th>Title</th><th>Description</th><th>Start Date</th><th>End Date</th><th>File</th></tr>
  <tr>
    <td>Road repair in Chaka block NIT-2026-88</td>
    <td>Estimated cost: Rs. 15 Lakh for FY 2025-26</td>
    <td>05/03/2026</td>
    <td>30/04/2026</td>
    <td><a href="https://cdn.s3waas.gov.in/uploads/2026/03/nit88.pdf">View</a></td>
  </tr>
</table>
"""


def test_end_to_end_pipeline_review_manual_import_and_gold_apis(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("jandata.collectors.base.collector.validate_outbound_url", lambda url, *a, **kw: url)

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=E2E_TENDER_HTML, headers={"content-type": "text/html"})

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    bronze = BronzeStorageBackend(local_root=tmp_path / "bronze")

    with TestingSessionLocal() as db:
        sync_source_registry(db, load_source_registry("configs/sources/prayagraj_sources.yaml"))
        sync_district_source_configs(db, load_district_config("configs/districts/prayagraj.yaml"))
        ents, rels = parse_lgd_csv("data/fixtures/prayagraj_lgd_sample.csv")
        GeographicMasterImporter(db, auto_create_communities=True).import_batch(ents, rels)

        create_user_with_role(
            db, email="admin@example.com", password="strong-password", display_name="Super Admin", role_name="SUPER_ADMIN"
        )
        create_user_with_role(
            db, email="rev@example.com", password="rev-password", display_name="Reviewer", role_name="DATA_REVIEWER"
        )
        db.commit()

        # Run permitted collector -> Bronze -> Silver -> Canonical
        run_source_collection(
            db,
            source_key="prayagraj_nic_tenders",
            district_key="prayagraj",
            max_pages=1,
            bronze_backend=bronze,
            http_client=http_client,
        )
        proc = process_staged_records(db, fallback_district_key="prayagraj")
        assert proc.projects_created == 1
        assert proc.tenders_created == 1
        db.commit()

        district_id = str(
            db.scalar(select(GeographicEntity.id).where(GeographicEntity.entity_type == "DISTRICT"))
        )

    def override_get_db():
        with TestingSessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    # Before publication, public Gold projects API must return empty list
    assert client.get("/api/v1/projects").json() == []

    # Authenticate via /auth/login
    rev_login = client.post("/api/v1/auth/login", json={"email": "rev@example.com", "password": "rev-password"})
    assert rev_login.status_code == 200
    rev_headers = {"Authorization": f"Bearer {rev_login.json()['access_token']}"}

    admin_login = client.post("/api/v1/auth/login", json={"email": "admin@example.com", "password": "strong-password"})
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

    # Reviewer cannot call DISTRICT_ADMIN-only publish/retract? Reviewer CAN publish staged, CANNOT retract
    pub_res = client.post("/api/v1/admin/publish-staged", headers=rev_headers)
    assert pub_res.status_code == 200
    assert pub_res.json()["published"]["projects"] == 1
    assert pub_res.json()["published"]["tenders"] == 1

    # Now Gold API exposes the verified published project with source attribution & null unknown expenditure
    projects = client.get("/api/v1/projects").json()
    assert len(projects) == 1
    proj_id = projects[0]["id"]
    assert projects[0]["tender_value"] == "1500000.00"
    assert projects[0]["actual_expenditure"] is None
    assert len(projects[0]["source_references"]) == 1

    timeline = client.get(f"/api/v1/projects/{proj_id}/timeline").json()
    assert len(timeline) == 1
    assert timeline[0]["event_type"] == "TENDER_PUBLISHED"

    # Manual CSV scheme import preview + confirm + review approve + rollback test
    csv_data = (
        "name,name_hi,department,category,description,benefits_text,official_application_url,source_url\n"
        "Kisan Samman Yojana,किसान सम्मान योजना,Agriculture,RURAL_DEVELOPMENT,Direct income support,Rs 6000/yr,https://pmkisan.gov.in,https://pmkisan.gov.in\n"
    ).encode("utf-8")
    prev = client.post(
        "/api/v1/admin/imports",
        headers=rev_headers,
        data={"record_type": "GOVERNMENT_SCHEME", "confirm": "false"},
        files={"file": ("schemes.csv", csv_data, "text/csv")},
    )
    assert prev.status_code == 200
    assert prev.json()["valid_rows"] == 1
    assert client.get("/api/v1/schemes").json() == []

    conf = client.post(
        "/api/v1/admin/imports",
        headers=rev_headers,
        data={"record_type": "GOVERNMENT_SCHEME", "confirm": "true"},
        files={"file": ("schemes.csv", csv_data, "text/csv")},
    )
    assert conf.status_code == 200
    assert conf.json()["imported_count"] == 1
    raw_doc_id = conf.json()["raw_document_id"]

    # Review queue shows the manual scheme; reviewer approves & publishes it
    queue = client.get("/api/v1/admin/review-queue", headers=rev_headers).json()
    assert len(queue) == 1
    review_id = queue[0]["review_id"]
    approve = client.post(
        f"/api/v1/admin/reviews/{review_id}/approve",
        headers=rev_headers,
        json={"notes": "Verified scheme link", "publish": True},
    )
    assert approve.status_code == 200

    schemes = client.get("/api/v1/schemes").json()
    assert len(schemes) == 1
    assert schemes[0]["name"] == "Kisan Samman Yojana"

    # Geography dashboard & unified search
    dash = client.get(f"/api/v1/geography/{district_id}/dashboard").json()
    assert dash["counts"]["published_projects"] == 1
    search = client.get("/api/v1/search", params={"q": "Chaka"}).json()
    assert len(search["projects"]) == 1

    # Excel upload preview works too
    wb = Workbook()
    ws = wb.active
    ws.append(["title", "department", "source_url"])
    ws.append(["Canal Desilting Project", "Irrigation", "https://prayagraj.nic.in/irrigation"])
    xlsx_buf = io.BytesIO()
    wb.save(xlsx_buf)
    xlsx_prev = client.post(
        "/api/v1/admin/imports",
        headers=rev_headers,
        data={"record_type": "DEVELOPMENT_PROJECT", "confirm": "false"},
        files={"file": ("projects.xlsx", xlsx_buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert xlsx_prev.status_code == 200
    assert xlsx_prev.json()["valid_rows"] == 1

    # Rollback retracts the imported scheme from Gold API (requires DISTRICT_ADMIN/SUPER_ADMIN)
    assert (
        client.post(f"/api/v1/admin/imports/{raw_doc_id}/rollback", headers=rev_headers).status_code
        == 403
    )
    rb = client.post(f"/api/v1/admin/imports/{raw_doc_id}/rollback", headers=admin_headers)
    assert rb.status_code == 200
    assert rb.json()["retracted"]["schemes"] == 1
    assert client.get("/api/v1/schemes").json() == []

    # Audit & version history recorded on project
    hist = client.get(
        f"/api/v1/admin/records/DEVELOPMENT_PROJECT/{proj_id}/history", headers=rev_headers
    ).json()
    assert len(hist["versions"]) >= 1
    assert len(hist["audit_logs"]) >= 1

    app.dependency_overrides.clear()
