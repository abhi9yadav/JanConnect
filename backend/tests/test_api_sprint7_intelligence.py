from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.core.database import Base, get_db
from backend.app.core.rate_limit import rate_limiter
from backend.app.main import app
from backend.app.models.civic import DevelopmentProject, ProjectLocation
from backend.app.models.community import Community
from backend.app.models.geography import GeographicEntity
from jandata.collectors.lgd.csv_importer import parse_lgd_csv
from jandata.geolocation.importer import GeographicMasterImporter


def test_notifications_ai_sahayak_share_analytics_and_ads_flag():
    rate_limiter.reset()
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

        pub_proj = DevelopmentProject(
            project_name="Chaka Solar Street Light Project",
            category="ELECTRICITY",
            official_status="TENDER_ANNOUNCED",
            publication_state="PUBLISHED",
            source_references=[{"source_url": "https://prayagraj.nic.in/solar"}],
        )
        # Unpublished draft MUST NEVER be retrieved by AI Jan Sahayak
        unpub_proj = DevelopmentProject(
            project_name="Unverified Secret Draft Road",
            category="ROADS",
            official_status="UNKNOWN",
            publication_state="PENDING_REVIEW",
            source_references=[{"source_url": "https://prayagraj.nic.in/draft"}],
        )
        db.add_all([pub_proj, unpub_proj])
        db.flush()
        db.add(ProjectLocation(project_id=pub_proj.id, entity_id=block.id, certainty="VERIFIED_EXACT"))
        db.commit()

        district_id = str(district.id)
        proj_id = str(pub_proj.id)
        comm_id = str(db.scalar(select(Community.id).where(Community.community_type == "DISTRICT")))

    def override_get_db():
        with TestingSessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    # 1. Notification trigger on community reply + preference opt-out
    u1 = client.post(
        "/api/v1/auth/register",
        json={"email": "author@example.com", "password": "password123", "display_name": "Asha"},
    ).json()["access_token"]
    u2 = client.post(
        "/api/v1/auth/register",
        json={"email": "replier@example.com", "password": "password123", "display_name": "Vikram"},
    ).json()["access_token"]
    h1 = {"Authorization": f"Bearer {u1}"}
    h2 = {"Authorization": f"Bearer {u2}"}

    post_id = client.post(
        f"/api/v1/communities/{comm_id}/posts",
        headers=h1,
        json={"post_type": "QUESTION", "title": "Solar lights status?", "body": "Any update?"},
    ).json()["id"]

    client.post(f"/api/v1/posts/{post_id}/comments", headers=h2, json={"body": "Tender published!"}).raise_for_status()
    notifs = client.get("/api/v1/notifications", headers=h1).json()
    assert len(notifs) == 1
    assert notifs[0]["category"] == "COMMUNITY_REPLY"
    assert client.post(f"/api/v1/notifications/{notifs[0]['id']}/read", headers=h1).json()["is_read"] is True

    # Disable COMMUNITY_REPLY -> subsequent reply does not emit notification
    client.put(
        "/api/v1/notifications/preferences",
        headers=h1,
        json={"category": "COMMUNITY_REPLY", "in_app_enabled": False, "push_enabled": False},
    ).raise_for_status()
    client.post(f"/api/v1/posts/{post_id}/comments", headers=h2, json={"body": "Second reply"}).raise_for_status()
    assert len(client.get("/api/v1/notifications", headers=h1).json()) == 1

    # 2. AI Jan Sahayak grounded retrieval (English, Hindi, grievance, and unavailable fallback)
    ai_ok = client.post(
        "/api/v1/ai/ask",
        json={"question": "What solar project is recorded?", "language": "en", "area_id": district_id},
    ).json()
    assert ai_ok["grounded"] is True
    assert "Chaka Solar Street Light Project" in ai_ok["answer"]
    assert ai_ok["citations"][0]["source_url"] == "https://prayagraj.nic.in/solar"
    assert ai_ok["uncertainty_note"] is not None

    # Unpublished record must NOT leak
    ai_secret = client.post(
        "/api/v1/ai/ask",
        json={"question": "Unverified Secret Draft Road", "language": "en"},
    ).json()
    assert ai_secret["grounded"] is False
    assert ai_secret["citations"] == []

    # Hindi grievance query
    ai_griev = client.post(
        "/api/v1/ai/ask",
        json={"question": "मुझे किसी स्थानीय समस्या की शिकायत कहाँ करनी चाहिए?"},
    ).json()
    assert ai_griev["grounded"] is True
    assert ai_griev["language"] == "hi"
    assert "jansunwai.up.nic.in" in ai_griev["answer"]

    # 3. Share summaries, analytics, and monetization flag
    share_p = client.get(f"/api/v1/share/projects/{proj_id}").json()
    assert share_p["sanctioned_amount"] == "Information not available"
    assert client.get(f"/api/v1/share/areas/{district_id}").json()["published_projects"] == 1
    assert client.get("/api/v1/analytics/summary").json()["published_projects"] == 1
    assert client.get("/api/v1/monetization/slots").json()["ads_enabled"] is False

    app.dependency_overrides.clear()
