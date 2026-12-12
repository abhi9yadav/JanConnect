from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.core.database import Base, get_db
from backend.app.main import app
from backend.app.models.civic import DevelopmentProject, ProjectLocation
from backend.app.models.geography import GeographicEntity
from jandata.collectors.lgd.csv_importer import parse_lgd_csv
from jandata.geolocation.importer import GeographicMasterImporter


def test_feed_entities_and_area_dashboard_relationships():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    with TestingSessionLocal() as db:
        ents, rels = parse_lgd_csv("data/fixtures/prayagraj_lgd_sample.csv")
        GeographicMasterImporter(db, auto_create_communities=True).import_batch(ents, rels)
        db.commit()

        district = db.scalar(select(GeographicEntity).where(GeographicEntity.entity_type == "DISTRICT"))
        block = db.scalar(select(GeographicEntity).where(GeographicEntity.entity_type == "BLOCK"))

        proj = DevelopmentProject(
            project_name="Chaka Drinking Water Pipeline",
            category="WATER",
            official_status="IN_PROGRESS",
            publication_state="PUBLISHED",
            source_references=[{"source_url": "https://prayagraj.nic.in/water"}],
        )
        db.add(proj)
        db.flush()
        db.add(ProjectLocation(project_id=proj.id, entity_id=block.id, certainty="VERIFIED_EXACT"))
        db.commit()
        district_id = str(district.id)

    def override_get_db():
        with TestingSessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    # Entities browse endpoint
    tehsils = client.get("/api/v1/geography/entities", params={"entity_type": "TEHSIL"}).json()
    assert len(tehsils) == 1
    assert tehsils[0]["name_en"] == "Karchhana"

    # Enriched Area Dashboard returns parent/children/electoral overlaps & descendant project count
    dash = client.get(f"/api/v1/geography/{district_id}/dashboard").json()
    assert dash["counts"]["published_projects"] == 1
    assert len(dash["relationships"]["parents"]) >= 1
    assert len(dash["relationships"]["children"]) >= 1
    assert len(dash["relationships"]["electoral_overlaps"]) >= 1

    # Local feed filters by followed district_id and finds descendant block's published project
    feed = client.get("/api/v1/feed", params={"area_ids": district_id}).json()
    assert feed["total"] == 1
    assert feed["items"][0]["origin"] == "OFFICIAL_RECORD"
    assert feed["items"][0]["title"] == "Chaka Drinking Water Pipeline"

    app.dependency_overrides.clear()
