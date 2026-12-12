from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from backend.app.core.database import Base, build_session_factory, get_db
from backend.app.main import app
from jandata.pipelines.state_elections import import_state
from jandata.storage.bronze import BronzeStorageBackend


def test_state_import_and_public_seats(tmp_path, monkeypatch):
    cfg = yaml.safe_load(Path("configs/states/up_elections.yaml").read_text("utf8"))
    for src in cfg["sources"]:
        src["config"]["file"] = str(Path(src["config"]["file"]).resolve())
    monkeypatch.chdir(tmp_path)
    storage = BronzeStorageBackend("bronze")
    monkeypatch.setattr(storage, "_try_write_s3", lambda *args: None)
    with build_session_factory("sqlite:///state.db")() as db:
        Base.metadata.create_all(db.get_bind())
        assert import_state(db, cfg, storage)["added_results"] == 4442
        db.commit()
        assert import_state(db, cfg, storage)["added_results"] == 0
        db.commit()
        monkeypatch.setitem(app.dependency_overrides, get_db, lambda: db)
        with TestClient(app) as client:
            rows = client.get("/api/v1/assembly-index").json()
            assert len({r["district_key"] for r in rows}) == 75
            assert len({r["parliament"]["id"] for r in rows}) == 80
            assert len({r["community_id"] for r in rows if r["community_id"]}) == 403
            assert sorted(int(r["code"]) for r in rows) == list(range(1, 404))
            assert all(r["name_hi"] for r in rows)
            seats = {r["code"]: r for r in rows}
            assert seats["265"]["district_key"] == "prayagraj"
            assert seats["328"]["district_key"] == "gorakhpur"
            assert seats["85"]["district_key"] == "mathura"
            candidates = client.get("/api/v1/elections?district=saharanpur").json()["candidates"]
            assert any(c["assembly_code"] == "1" and c["votes"] == 134513 for c in candidates)
            assert all(c["year"] == 2022 and int(c["assembly_code"]) <= 7 for c in candidates)
            for district, name in (("agra", "Akash Soni"), ("kheri", "Khushi Kinnar"), ("prayagraj", "HIRA MANI")):
                items = client.get("/api/v1/elections?district=" + district).json()["candidates"]
                assert any(item["name"] == name for item in items)
            assert len(client.get("/api/v1/schemes").json()) == 7
            for question in ["Which assembly constituency?", "Government schemes"]:
                answer = client.post("/api/v1/ai/ask", json={
                    "question": question, "area_id": seats["1"]["id"]
                }).json()
                assert answer["grounded"] and answer["citations"][0]["source_url"]
            cfg["sources"][-1]["config"]["sha256"] = "0" * 64
            with pytest.raises(ValueError, match="checksum"):
                import_state(db, cfg, storage)
