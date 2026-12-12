from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.core.database import Base, get_db
from backend.app.core.rate_limit import rate_limiter
from backend.app.main import app
from backend.app.models.civic import DevelopmentProject
from backend.app.models.community import Community
from backend.app.models.geography import GeographicEntity
from backend.app.modules.authentication.security import create_user_with_role
from jandata.collectors.lgd.csv_importer import parse_lgd_csv
from jandata.geolocation.importer import GeographicMasterImporter


def test_community_chaupal_demands_reports_moderation_and_account_deletion():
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
        create_user_with_role(
            db, email="mod@example.com", password="mod-password", display_name="Mod", role_name="COMMUNITY_MODERATOR"
        )
        proj = DevelopmentProject(
            project_name="Chaka Main Road",
            category="ROADS",
            official_status="IN_PROGRESS",
            publication_state="PUBLISHED",
            source_references=[{"source_url": "https://prayagraj.nic.in/road"}],
        )
        db.add(proj)
        db.commit()
        district_id = str(db.scalar(select(GeographicEntity.id).where(GeographicEntity.entity_type == "DISTRICT")))
        proj_id = str(proj.id)
        comm_id = str(db.scalar(select(Community.id).where(Community.community_type == "DISTRICT")))

    def override_get_db():
        with TestingSessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    # 1. Citizen registration + location follow + bookmark
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "citizen1@example.com",
            "password": "password123",
            "display_name": "Ramesh",
            "preferred_language": "hi",
        },
    )
    assert reg.status_code == 200
    c_headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    mod_login = client.post("/api/v1/auth/login", json={"email": "mod@example.com", "password": "mod-password"})
    m_headers = {"Authorization": f"Bearer {mod_login.json()['access_token']}"}

    assert client.post("/api/v1/users/me/locations", headers=c_headers, json={"entity_id": district_id}).status_code == 200
    assert len(client.get("/api/v1/users/me/locations", headers=c_headers).json()) == 1
    assert client.post("/api/v1/bookmarks", headers=c_headers, json={"target_type": "PROJECT", "target_id": proj_id}).status_code == 200
    assert len(client.get("/api/v1/bookmarks", headers=c_headers).json()) == 1

    # 2. Digital Chaupal join, post, comment, reaction, poll, and PII auto-moderation
    assert client.post(f"/api/v1/communities/{comm_id}/join", headers=c_headers).json()["joined"] is True
    post = client.post(
        f"/api/v1/communities/{comm_id}/posts",
        headers=c_headers,
        json={"post_type": "DISCUSSION", "title": "Road drainage update", "body": "Water logging near crossing"},
    ).json()
    assert post["moderation_status"] == "PUBLISHED"
    post_id = post["id"]

    assert client.post(f"/api/v1/posts/{post_id}/comments", headers=c_headers, json={"body": "Agreed, needs culvert"}).status_code == 200
    assert client.post(f"/api/v1/posts/{post_id}/reactions", headers=c_headers, json={"reaction_type": "UPVOTE"}).json()["reactions_count"] == 1

    # Post containing 12-digit Aadhaar-like number must be scrubbed and held for moderation
    pii_post = client.post(
        f"/api/v1/communities/{comm_id}/posts",
        headers=c_headers,
        json={"post_type": "QUESTION", "title": "Check ID", "body": "My number is 1234 5678 9012"},
    ).json()
    assert pii_post["moderation_status"] == "PENDING_MODERATION"

    # Polls
    poll = client.post(
        f"/api/v1/communities/{comm_id}/polls",
        headers=c_headers,
        json={"question": "Priority for ward?", "options": ["Street Lights", "Library"]},
    ).json()
    assert client.post(f"/api/v1/polls/{poll['id']}/vote", headers=c_headers, json={"option_index": 0}).status_code == 200

    # 3. Citizen Ground Reality Report (valid PNG upload + invalid rejection + moderator publish)
    # Citizen cannot access moderation queue
    assert client.get("/api/v1/moderation/reports", headers=c_headers).status_code == 403
    assert len(client.get("/api/v1/moderation/reports", headers=m_headers).json()) >= 1

    bad_upload = client.post(
        "/api/v1/citizen-reports",
        headers=c_headers,
        data={"entity_id": district_id, "title": "Bad file", "description": "Testing", "observation_date": "2026-12-01"},
        files={"attachment": ("evil.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad_upload.status_code == 400

    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    rep = client.post(
        "/api/v1/citizen-reports",
        headers=c_headers,
        data={
            "entity_id": district_id,
            "project_id": proj_id,
            "title": "Culvert work unfinished",
            "description": "Observed at Chaka crossing",
            "observation_date": "2026-12-01",
        },
        files={"attachment": ("site.png", png_bytes, "image/png")},
    )
    assert rep.status_code == 200
    assert rep.json()["provenance_label"] == "CITIZEN_REPORTED"
    rep_id = rep.json()["id"]

    mine = f"/api/v1/citizen-reports/mine?entity_id={district_id}"
    progress = f"/api/v1/citizen-reports/{rep_id}/progress?status=RESOLVED"
    assert client.get(mine, headers=c_headers).json()[0]["review_status"] == "PENDING"
    assert client.get(mine, headers=m_headers).json() == []
    assert client.post(progress, headers=c_headers).status_code == 409
    # Moderator approves citizen report; official project status remains IN_PROGRESS
    assert (
        client.post(
            f"/api/v1/moderation/citizen-reports/{rep_id}/decide",
            headers=m_headers,
            json={"decision": "PUBLISH"},
        ).status_code
        == 200
    )
    assert client.post(progress, headers=m_headers).status_code == 404
    assert client.post(progress, headers=c_headers).status_code == 200
    assert client.get(mine, headers=c_headers).json()[0]["timeline"][-1]["status"] == "RESOLVED"
    assert client.get("/api/v1/citizen-reports").json()[0]["citizen_progress"] == "RESOLVED"
    assert len(client.get(f"/api/v1/projects/{proj_id}/reports").json()) == 1
    assert client.get(f"/api/v1/projects/{proj_id}").json()["official_status"] == "IN_PROGRESS"

    # 4. Public Demand Board & idempotent support toggle
    demand = client.post(
        "/api/v1/demands",
        headers=c_headers,
        json={"entity_id": district_id, "category": "ROADS", "title": "Need zebra crossing", "description": "Near school"},
    ).json()
    d_id = demand["id"]
    # Toggling support removes user's initial support -> 0, toggling again -> 1
    assert client.post(f"/api/v1/demands/{d_id}/support", headers=c_headers).json()["support_count"] == 0
    assert client.post(f"/api/v1/demands/{d_id}/support", headers=c_headers).json()["support_count"] == 1
    assert "jansunwai.up.nic.in" in client.get("/api/v1/demands").json()["official_grievance_portal"]

    # 5. Account deletion anonymizes user & prevents login
    assert client.delete("/api/v1/auth/me", headers=c_headers).status_code == 200
    assert client.post("/api/v1/auth/login", json={"email": "citizen1@example.com", "password": "password123"}).status_code == 401

    app.dependency_overrides.clear()
