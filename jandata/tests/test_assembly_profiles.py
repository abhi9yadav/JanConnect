from pathlib import Path

import pytest
import yaml

from backend.app.core.database import Base, build_session_factory
from backend.app.api.v1.elections import elections
from jandata.pipelines.assembly_profiles import parse, publish
from jandata.pipelines.state_elections import import_state
from jandata.storage.bronze import BronzeStorageBackend, compute_sha256

URL = "https://upvidhansabhaproceedings.gov.in/en/member-s-information"
MLA = b"code,as_of,name,party\n1,2025-01-01,Test Member,\n"


def test_unreviewed():
    with pytest.raises(ValueError, match="checksum"):
        parse(MLA, "MLA", URL, "0" * 64)
    with pytest.raises(ValueError, match="source"):
        parse(MLA, "MLA", "https://example.org/", compute_sha256(MLA))


def test_profiles(tmp_path, monkeypatch):
    storage = BronzeStorageBackend("bronze")
    monkeypatch.setattr(storage, "_try_write_s3", lambda *a: None)
    config = yaml.safe_load(Path("configs/states/up_elections.yaml").read_text("utf8"))
    for source in config["sources"]:
        source["config"]["file"] = str(Path(source["config"]["file"]).resolve())
    monkeypatch.chdir(tmp_path)
    with build_session_factory("sqlite://")() as db:
        Base.metadata.create_all(db.get_bind())
        import_state(db, config, storage)
        db.flush()
        def ingest(body, kind="MLA", url=URL):
            return publish(db, body, kind, url, compute_sha256(body), storage)
        def result():
            return elections("saharanpur", db)
        assert not result()["members"]
        assert ingest(MLA) == 1
        assert ingest(MLA) == 0
        newer = MLA.replace(b"2025", b"2026").replace(b"Test Member", b"Updated")
        assert ingest(newer) == 1
        assert result()["members"]["1"]["name"] == "Updated"
        with pytest.raises(ValueError, match="older"):
            ingest(MLA)
        csv = (b"code,as_of,reference,name,education,assets,liabilities,cases\n"
               b"1,2022-01-01,eci:india:uttar-pradesh:2022:1:1,Umar Ali Khan,,123.45,,0\n")
        url = "https://affidavit.eci.gov.in/"
        with pytest.raises(ValueError, match="mismatch"):
            ingest(csv.replace(b"Umar", b"Other"), "AFFIDAVIT", url)
        with pytest.raises(ValueError, match="exact"):
            ingest(csv.replace(b"123.45", b"123.451"), "AFFIDAVIT", url)
        assert ingest(csv, "AFFIDAVIT", url) == 1
        records = [c for c in result()["candidates"] if c["affidavit"]]
        assert len(records) == 1
        a = records[0]["affidavit"]
        assert a["assets"] == "123.45" and a["cases"] == 0 and a["education"] is None
        assert a["source_url"] == url and a["sha256"] == compute_sha256(csv)
