from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.core.database import Base, build_engine, build_session_factory, get_db
from backend.app.main import app
from backend.app.models.geography import GeographicEntity
from backend.app.models.ingestion import RawDocument
from jandata.collectors.district.assembly import import_table
from jandata.collectors.district.candidates import import_register
from backend.app.models.ingestion import ExtractedRecord
from jandata.collectors.district.geography_html import build_base_hierarchy_from_config
from jandata.config_loader import load_district_config
from jandata.geolocation.importer import GeographicMasterImporter
from jandata.sources.registry import load_source_registry, sync_source_registry
from jandata.storage.bronze import BronzeStorageBackend, compute_sha256


def test_directory(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path.as_posix()}/pilot.db"
    Base.metadata.create_all(build_engine(url))
    cfg = load_district_config("configs/districts/deoria.yaml")
    binding = cfg.sources[0]
    binding.config["file"] = str(Path(binding.config["file"]).resolve())
    register = cfg.sources[1]
    register.config["file"] = str(Path(register.config["file"]).resolve())
    storage = BronzeStorageBackend("bronze")
    monkeypatch.setattr(storage, "_try_write_s3", lambda *args: None)
    with build_session_factory(url)() as db:
        sync_source_registry(db, load_source_registry("configs/sources/deoria_sources.yaml"))
        monkeypatch.chdir(tmp_path)
        for attempt in range(2):
            base, links = build_base_hierarchy_from_config(cfg, "config")
            seats, edges = import_table(db, cfg, binding, storage=storage)
            result = GeographicMasterImporter(db, False).import_batch(base + seats, links + edges)
            db.commit()
            if attempt:
                assert result.entities_created == result.relationships_created == 0
        raw = db.scalars(select(RawDocument)).one()
        assert compute_sha256(Path(raw.storage_uri[7:]).read_bytes()) == raw.sha256_checksum
        assert import_register(db, cfg, register, storage=storage) == 7
        assert import_register(db, cfg, register, storage=storage) == 0
        db.commit()
        monkeypatch.setitem(app.dependency_overrides, get_db, lambda: db)
        with TestClient(app) as client:
            route = "/api/v1/constituencies?district="
            assert client.get(route + "unknown").json()["items"] == []
            items = client.get(route + cfg.district.key).json()["items"]
            assert len(items) == 7
            assert {i["code"]: i["parliament"]["code"] for i in items} == {
                "336": "67", "337": "66", "338": "66", "339": "66",
                "340": "71", "341": "71", "342": "67",
            }
            assert all(i["source"]["sha256"] == raw.sha256_checksum for i in items)
            api = "/api/v1/elections?district="
            candidates = client.get(api + cfg.district.key).json()["candidates"]
            assert len(candidates) == 7
            assert all(c["year"] == 2024 and c["parliament"]["code"] == "66" for c in candidates)
            assert client.get(api + "other").json()["candidates"] == []
            url = f"/api/v1/candidates/{candidates[0]['id']}?district={cfg.district.key}"
            assert client.get(url).json() == candidates[0]
            db.scalar(select(ExtractedRecord).where(
                ExtractedRecord.payload_json["name"].as_string() == candidates[0]["name"]
            )).publication_state = "RETRACTED"
            db.commit()
            assert import_register(db, cfg, register, storage=storage) == 0
            assert client.get(url).status_code == 404
            hidden = db.scalar(select(GeographicEntity).where(GeographicEntity.external_code == "337"))
            hidden.verification_status = "PENDING"
            db.commit()
            assert len(client.get(route + cfg.district.key).json()["items"]) == 6
        binding.config["sha256"] = "0" * 64
        with pytest.raises(ValueError, match="checksum"):
            import_table(db, cfg, binding, storage=storage)
