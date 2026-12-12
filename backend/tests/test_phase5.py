import io
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.core.database import Base, get_db
from backend.app.core.rate_limit import rate_limiter
from backend.app.main import app
from backend.app.models.community import Community
from backend.app.modules.authentication.security import create_user_with_role
from jandata.collectors.lgd.csv_importer import parse_lgd_csv
from jandata.geolocation.importer import GeographicMasterImporter


def test_issue_cycle(monkeypatch, tmp_path):
    rate_limiter.reset()
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        ents, rels = parse_lgd_csv("data/fixtures/prayagraj_lgd_sample.csv")
        GeographicMasterImporter(db, auto_create_communities=True).import_batch(ents, rels)
        create_user_with_role(db, email="review@example.org", password="moderate123",
                              display_name="Reviewer", role_name="COMMUNITY_MODERATOR")
        db.commit()
        comm = db.scalar(select(Community))
        area, community = str(comm.entity_id), str(comm.id)
    monkeypatch.chdir(tmp_path)

    def session():
        with Session(engine) as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, session)
    sent = []
    def mock_send(url, **kw):
        sent.append(kw["json"])
        return httpx.Response(200, request=httpx.Request("POST", url), json={"data": {"status": "ok"}})
    monkeypatch.setattr(httpx, "post", mock_send)

    def picture(color):
        buf = io.BytesIO()
        Image.new("RGB", (80, 80), color).save(buf, "PNG")
        return ("site.png", buf.getvalue(), "image/png")

    with TestClient(app) as client:
        api = "/api/v1"
        def login(name):
            response = client.post(api + "/auth/" + ("login" if name == "review" else "register"),
                json={"email": name+"@example.org", "password":"moderate123", **(
                    {} if name == "review" else {"display_name":name,"preferred_language":"hi"})})
            return {"Authorization":"Bearer " + response.json()["access_token"]}
        owner, peer, mod = login("owner"), login("peer"), login("review")
        data = dict(entity_id=area, title="Broken water supply", description="At the crossing", observation_date="2026-01-12")
        reports = api+"/citizen-reports"
        issue = client.post(reports, headers=owner, data=data, files={"before_photo":picture("red")})
        assert issue.status_code == 200, issue.text
        rid = issue.json()["id"]
        assert client.post(reports, headers=owner, data={**data,"title":"BROKEN water supply!"}).status_code == 409
        similar = api+"/issues/similar?entity_id="+area+"&title=broken%20water%20suply"
        assert not client.get(similar, headers=peer).json()
        assert client.get(similar, headers=owner).json()[0]["title"] == data["title"]
        assert not client.get(reports+"/mine", headers=peer).json()
        photos = api+"/issues/"+rid+"/photos"
        assert client.post(photos+"?stage=AFTER", headers=peer, files={"photo":picture("blue")}).status_code == 404
        assert client.post(photos+"?stage=AFTER", headers=owner, files={"photo":picture("red")}).status_code == 409
        assert client.post(photos+"?stage=AFTER", headers=owner, files={"photo":picture("blue")}).status_code == 200
        assert client.get(api+"/moderation/issues", headers=owner).status_code == 403
        assert client.get(api+"/moderation/issues", headers=mod).json()[0]["id"] == rid
        pending = api+"/moderation/issue-photos"
        assert client.get(pending, headers=owner).status_code == 403
        items = client.get(pending, headers=mod).json()
        assert len(items) == 2
        for p in items:
            url = pending+"/"+p["id"]
            assert client.get(url, headers=mod).headers["content-type"] == "image/jpeg"
            decision = "APPROVED" if p["stage"] == "BEFORE" else "REJECTED"
            assert client.post(url+"?decision="+decision, headers=mod).status_code == 200
            assert client.get(api+"/issue-photos/"+p["id"]).status_code == 404
        alerts = api+"/notifications"
        device = {"token":"ExpoPushToken[testing1234]", "enabled":True}
        assert client.put(alerts+"/device", headers=owner, json=device).status_code == 200
        pref = {"category":"ISSUE_UPDATE","push_enabled":True}
        assert client.put(alerts+"/preferences", headers=owner, json=pref).status_code == 200
        decide = api+"/moderation/citizen-reports/"+rid+"/decide"
        assert client.post(decide, headers=mod, json={"decision":"PUBLISH"}).status_code == 200
        assert len(sent) == 1 and sent[0]["to"] == device["token"]
        assert client.get(alerts, headers=owner).json()[0]["category"] == "ISSUE_UPDATE"
        assert len(client.get(similar, headers=peer).json()) == 1
        assert len(client.get(photos).json()) == 1
        for p in items:
            assert client.get(api+"/issue-photos/"+p["id"]).status_code == (200 if p["stage"]=="BEFORE" else 404)
        support = api+"/issues/"+rid+"/support"
        trend = api+"/issues/trending?entity_id="
        assert client.post(support, headers=peer).json()["supported"]
        assert client.get(trend+area).json()[0]["supports"] == 1
        assert not client.get(trend+str(uuid4())).json()
        assert not client.post(support, headers=peer).json()["supported"]
        update = reports+"/"+rid+"/progress?status=IMPROVING"
        assert client.post(update, headers=peer).status_code == 404
        assert client.post(update, headers=owner).status_code == 200
        timeline = client.get(reports+"/mine", headers=owner).json()[0]["timeline"]
        assert [e["status"] for e in timeline] == ["PENDING","AFTER_UPLOADED","BEFORE_APPROVED","AFTER_REJECTED","PUBLISH","IMPROVING"]
        assert client.put(alerts+"/preferences",headers=owner,json={**pref,"push_enabled":False}).status_code == 200
        assert client.post(decide,headers=mod,json={"decision":"DISPUTE"}).status_code == 200
        assert len(sent) == 1 and not client.get(trend+area).json()
        posts = api+"/communities/"+community+"/posts"
        for text in ("Forward this to all", "free free free free free"):
            result = client.post(posts, headers=peer, json={"title":"Test post","body":text})
            assert result.json()["moderation_status"] == "PENDING_MODERATION"
        assert not client.get(posts).json()
        queue = api+"/moderation/reports"
        flags = client.get(queue, headers=mod).json()
        assert {f["reason_category"] for f in flags} == {"CLAIM_REVIEW", "POSSIBLE_SPAM"}
        for flag in flags:
            assert flag["body"]
            assert client.post(queue+"/"+flag["id"]+"/resolve", headers=mod,
                               json={"action":"REMOVE_CONTENT"}).status_code == 200
        post = client.post(posts, headers=peer, json={"title":"Bus stop","body":"Please add seating"}).json()
        comments = api+"/posts/"+post["id"]+"/comments"
        assert client.post(comments, headers=owner, json={"body":"Forward to all"}).json()["moderation_status"] == "PENDING_MODERATION"
        assert not client.get(comments).json()
        flag = client.get(queue, headers=mod).json()[0]
        assert flag["target_type"] == "COMMENT"
        assert client.post(queue+"/"+flag["id"]+"/resolve", headers=mod, json={"action":"DISMISS"}).status_code == 200
        assert len(client.get(comments).json()) == 1
