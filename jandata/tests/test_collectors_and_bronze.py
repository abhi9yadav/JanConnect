from pathlib import Path

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import Base, build_engine
from backend.app.models.ingestion import (
    DataSource,
    ExtractedRecord,
    IngestionRun,
    NormalizationError,
    RawDocument,
)
from jandata.collectors.district.s3waas_notices import parse_indian_date, parse_s3waas_notice_table
from jandata.collectors.municipality.pda_prayagraj import parse_pda_date, parse_pda_homepage_links
from jandata.collectors.municipality.prayagraj_mc import parse_pmc_wards_html
from jandata.config_loader import load_district_config
from jandata.pipelines.runner import run_district_collection, run_source_collection
from jandata.sources.registry import (
    load_source_registry,
    sync_district_source_configs,
    sync_source_registry,
)
from jandata.storage.bronze import BronzeStorageBackend

S3WAAS_FIXTURE_P1 = """
<html><body>
<table>
  <thead><tr><th>Title</th><th>Description</th><th>Start Date</th><th>End Date</th><th>File</th></tr></thead>
  <tbody>
    <tr>
      <td>Road Repair Tender NIT No: PWD-2026-14</td>
      <td>Repair of rural road in Phulpur block</td>
      <td>05/03/2026</td>
      <td>30/04/2026</td>
      <td><a href="https://cdn.s3waas.gov.in/uploads/2026/03/tender14.pdf">View (520 KB)</a></td>
    </tr>
    <tr>
      <td>Public Health Camp Notice</td>
      <td></td>
      <td>07/11/2026</td>
      <td>07/12/2026</td>
      <td><a href="https://cdn.s3waas.gov.in/uploads/2026/11/camp.pdf">View</a></td>
    </tr>
  </tbody>
</table>
<ul class="page-numbers">
  <li><a class="next page-numbers" href="https://prayagraj.nic.in/notice_category/announcements/page/2/">Next</a></li>
</ul>
</body></html>
"""

S3WAAS_FIXTURE_P2 = """
<html><body>
<table>
  <thead><tr><th>Title</th><th>Description</th><th>Start Date</th><th>End Date</th><th>File</th></tr></thead>
  <tbody>
    <tr>
      <td>District Survey Report Notice</td>
      <td>Public consultation</td>
      <td>30/10/2026</td>
      <td>30/11/2026</td>
      <td><a href="https://cdn.s3waas.gov.in/uploads/2026/10/dsr.pdf">View</a></td>
    </tr>
  </tbody>
</table>
</body></html>
"""


def test_parsers_s3waas_pda_and_pmc():
    rows, next_url = parse_s3waas_notice_table(
        S3WAAS_FIXTURE_P1, "https://prayagraj.nic.in/notice_category/announcements/"
    )
    assert len(rows) == 2
    assert rows[0]["attachments"][0]["url"].endswith("tender14.pdf")
    assert next_url == "https://prayagraj.nic.in/notice_category/announcements/page/2/"

    aria_next_html = """
    <table><tr><th>Title</th><th>Description</th><th>Start Date</th><th>End Date</th><th>File</th></tr></table>
    <a aria-label="Next page" href="https://prayagraj.nic.in/past-notices/tenders/page/2">Next »</a>
    """
    _, aria_next_url = parse_s3waas_notice_table(
        aria_next_html, "https://prayagraj.nic.in/past-notices/tenders/index.html/"
    )
    assert aria_next_url == "https://prayagraj.nic.in/past-notices/tenders/page/2"
    assert parse_indian_date("07/11/2026") == "2026-11-07"
    assert parse_indian_date("bad-date") is None

    pda_html = """
    <html><body>
      <a href="../admin/tender/Scan_0001.pdf">• E-Tender Notice, NIT No:- 43, Dated:- 28 November 2026</a>
      <a href="../admin/news/plan.pdf">• प्रयागराज महायोजना-2031 सूचना</a>
    </body></html>
    """
    pda_rows = parse_pda_homepage_links(pda_html, "https://www.pdaprayagraj.org/")
    assert len(pda_rows) == 2
    assert pda_rows[0]["pdf_url"] == "https://www.pdaprayagraj.org/admin/tender/Scan_0001.pdf"
    assert pda_rows[0]["is_tender"] is True
    assert pda_rows[1]["is_tender"] is False
    assert parse_pda_date("NIT No:- 43, Dated:- 28 November 2026") == "2026-11-28"

    pmc_html = """
    <table>
      <tr><th>Sr.No.</th><th>Zone</th><th>Ward</th><th>Mohalla</th></tr>
      <tr><td>1</td><td>Zone-1</td><td>28-JHULEY LAL NAGAR</td><td>BHUSAULI TOLA</td></tr>
    </table>
    """
    ents, rels = parse_pmc_wards_html(pmc_html, "prayagraj", "https://www.prayagrajmc.up.gov.in/")
    assert any(e.entity_type == "ULB" for e in ents)
    assert any(e.entity_type == "ZONE" and e.name_en == "Zone-1" for e in ents)
    assert any(e.entity_type == "WARD" and e.external_code == "28" for e in ents)
    assert any(e.entity_type == "LOCALITY" for e in ents)
    assert len(rels) == 5


def test_runner_bronze_idempotency_dry_run_retries_and_isolation(tmp_path: Path, monkeypatch):
    # Disable real DNS resolution in unit test since MockTransport intercepts HTTP
    monkeypatch.setattr("jandata.collectors.base.collector.validate_outbound_url", lambda url, *a, **kw: url)

    engine = build_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    attempts = {"tenders": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "announcements/page/2" in url:
            return httpx.Response(200, text=S3WAAS_FIXTURE_P2, headers={"content-type": "text/html"})
        if "announcements" in url:
            return httpx.Response(200, text=S3WAAS_FIXTURE_P1, headers={"content-type": "text/html"})
        if "notice_category/tenders" in url:
            attempts["tenders"] += 1
            if attempts["tenders"] == 1:
                return httpx.Response(503, text="Transient error")
            return httpx.Response(200, text="<html><body></body></html>", headers={"content-type": "text/html"})
        if "past-notices/tenders" in url:
            return httpx.Response(500, text="Server down")
        return httpx.Response(200, text="<html><body></body></html>", headers={"content-type": "text/html"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    bronze = BronzeStorageBackend(local_root=tmp_path / "bronze")

    with SessionLocal() as db:
        sync_source_registry(db, load_source_registry("configs/sources/prayagraj_sources.yaml"))
        sync_district_source_configs(db, load_district_config("configs/districts/prayagraj.yaml"))
        db.commit()

        # 1. Dry-run writes nothing
        dry = run_source_collection(
            db,
            source_key="prayagraj_nic_announcements",
            district_key="prayagraj",
            dry_run=True,
            max_pages=2,
            bronze_backend=bronze,
            http_client=client,
        )
        assert dry.status == "COMPLETED"
        assert dry.records_new == 3
        assert db.scalar(select(func.count(RawDocument.id))) == 0
        assert db.scalar(select(func.count(ExtractedRecord.id))) == 0

        # 2. Real run persists Bronze + Silver across 2 paginated pages
        first = run_source_collection(
            db,
            source_key="prayagraj_nic_announcements",
            district_key="prayagraj",
            dry_run=False,
            max_pages=2,
            bronze_backend=bronze,
            http_client=client,
        )
        assert first.status == "COMPLETED"
        assert first.items_discovered == 2
        assert first.raw_documents_new == 2
        assert first.records_new == 3

        # 3. Repeated run is idempotent (0 new Bronze, 0 new Silver)
        second = run_source_collection(
            db,
            source_key="prayagraj_nic_announcements",
            district_key="prayagraj",
            dry_run=False,
            max_pages=2,
            bronze_backend=bronze,
            http_client=client,
        )
        assert second.status == "COMPLETED"
        assert second.raw_documents_new == 0
        assert second.raw_documents_duplicate == 2
        assert second.records_new == 0
        assert second.records_duplicate == 3

        # 4. Blocked / manual sources are safely skipped
        skipped = run_source_collection(db, source_key="ogd_india_api", bronze_backend=bronze)
        assert skipped.status == "SKIPPED"

        # 5. District batch isolates failing source (past_tenders=500) while tenders retries 503->200
        batch = run_district_collection(
            db,
            district_key="prayagraj",
            max_pages=2,
            bronze_backend=bronze,
            http_client=client,
        )
        statuses = {r.source_key: r.status for r in batch}
        assert statuses["prayagraj_nic_past_tenders"] == "FAILED"
        assert statuses["prayagraj_nic_tenders"] == "COMPLETED"
        assert attempts["tenders"] >= 2
        assert db.scalar(select(func.count(NormalizationError.id))) >= 1
        assert db.scalar(select(func.count(IngestionRun.id))) >= 4
        failed_src = db.scalar(select(DataSource).where(DataSource.source_key == "prayagraj_nic_past_tenders"))
        assert failed_src is not None and failed_src.last_failure_at is not None
