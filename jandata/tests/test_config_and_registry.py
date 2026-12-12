import pytest
from sqlalchemy import func, select

from backend.app.core.database import Base, build_engine, build_session_factory
from backend.app.models.ingestion import DataSource, SourceConfiguration
from jandata.config_loader import load_district_config
from jandata.security.url_guard import UnsafeURLError, validate_outbound_url
from jandata.sources.registry import (
    load_source_registry,
    sync_district_source_configs,
    sync_source_registry,
)


def make_memory_session():
    engine = build_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    return build_session_factory("sqlite:///:memory:")


def test_load_prayagraj_district_config():
    cfg = load_district_config("configs/districts/prayagraj.yaml")
    assert cfg.district.key == "prayagraj"
    assert cfg.district.name == "Prayagraj"
    assert "Allahabad" in cfg.district.aliases
    assert "प्रयागराज" in cfg.district.aliases
    assert cfg.district.timezone == "Asia/Kolkata"
    assert len(cfg.sources) >= 5


def test_source_registry_sync_is_idempotent():
    engine = build_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    from sqlalchemy.orm import sessionmaker

    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    entries = load_source_registry("configs/sources/prayagraj_sources.yaml")
    district_cfg = load_district_config("configs/districts/prayagraj.yaml")

    with SessionLocal() as db:
        first = sync_source_registry(db, entries)
        bind_first = sync_district_source_configs(db, district_cfg)
        db.commit()
        assert first["created"] == len(entries)
        assert bind_first["bound"] > 0

        second = sync_source_registry(db, entries)
        bind_second = sync_district_source_configs(db, district_cfg)
        db.commit()
        assert second["created"] == 0
        assert second["updated"] == len(entries)
        assert db.scalar(select(func.count(DataSource.id))) == len(entries)
        assert db.scalar(select(func.count(SourceConfiguration.id))) == bind_second["bound"]


def test_ssrf_url_guard():
    allowed = ["prayagraj.nic.in", "cdn.s3waas.gov.in"]
    assert (
        validate_outbound_url(
            "https://prayagraj.nic.in/administrative-setup/", allowed, resolve_dns=False
        )
        == "https://prayagraj.nic.in/administrative-setup/"
    )

    for bad in [
        "http://127.0.0.1:8000/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5/internal",
        "file:///etc/passwd",
        "https://evil.example.com/payload",
    ]:
        with pytest.raises(UnsafeURLError):
            validate_outbound_url(bad, allowed, resolve_dns=False)
