from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.core.database import Base, get_db
from backend.app.main import app
from jandata.collectors.lgd.csv_importer import parse_lgd_csv
from jandata.geolocation.importer import GeographicMasterImporter
from jandata.sources.registry import load_source_registry, sync_source_registry


def make_test_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    with TestingSessionLocal() as db:
        entries = load_source_registry("configs/sources/prayagraj_sources.yaml")
        sync_source_registry(db, entries)
        ents, rels = parse_lgd_csv("data/fixtures/prayagraj_lgd_sample.csv")
        GeographicMasterImporter(db, auto_create_communities=True).import_batch(ents, rels)
        db.commit()

    def override_get_db():
        with TestingSessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)


def test_health_and_openapi():
    client = make_test_client()
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    oa = client.get("/api/v1/openapi.json")
    assert oa.status_code == 200
    assert "/api/v1/geography/search" in oa.json()["paths"]
    app.dependency_overrides.clear()


def test_geography_and_sources_endpoints():
    client = make_test_client()

    states = client.get("/api/v1/geography/states").json()
    assert len(states) == 1
    assert states[0]["name_en"] == "Uttar Pradesh"

    districts = client.get("/api/v1/geography/districts").json()
    assert len(districts) == 1
    district_id = districts[0]["id"]

    # Historical alias search: Allahabad -> Prayagraj
    search_resp = client.get("/api/v1/geography/search", params={"q": "Allahabad"})
    assert search_resp.status_code == 200
    assert any(item["name_en"] == "Prayagraj" for item in search_resp.json())

    rels = client.get(f"/api/v1/geography/{district_id}/relationships")
    assert rels.status_code == 200
    assert any(r["relationship_type"] == "ELECTORAL_OVERLAP" for r in rels.json())

    sources = client.get("/api/v1/sources")
    assert sources.status_code == 200
    assert len(sources.json()) >= 10
    app.dependency_overrides.clear()
