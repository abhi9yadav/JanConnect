from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import Base, build_engine
from backend.app.models.community import Community
from backend.app.models.geography import (
    GeographicAlias,
    GeographicEntity,
    GeographicRelationship,
)
from jandata.collectors.district.geography_html import (
    parse_admin_setup_html,
    parse_constituencies_html,
    parse_development_blocks_html,
    parse_tehsil_villages_html,
)
from jandata.collectors.lgd.csv_importer import parse_lgd_csv
from jandata.geolocation.importer import GeographicMasterImporter, search_geographic_entities


def test_lgd_csv_import_idempotency_and_multilingual_search():
    engine = build_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    entities, rels = parse_lgd_csv("data/fixtures/prayagraj_lgd_sample.csv")
    assert len(entities) == 6
    assert len(rels) == 5

    with SessionLocal() as db:
        importer = GeographicMasterImporter(db, auto_create_communities=True)
        first = importer.import_batch(entities, rels)
        db.commit()

        assert first.entities_created == 6
        assert first.relationships_created == 5
        # DISTRICT, BLOCK, VILLAGE, ASSEMBLY_CONSTITUENCY = 4 community-eligible entities
        assert first.communities_created == 4

        # Second identical import must not duplicate entities, aliases, relationships, or communities
        second = importer.import_batch(entities, rels)
        db.commit()
        assert second.entities_created == 0
        assert second.aliases_added == 0
        assert second.relationships_created == 0
        assert second.communities_created == 0

        assert db.scalar(select(func.count(GeographicEntity.id))) == 6
        assert db.scalar(select(func.count(Community.id))) == 4
        assert db.scalar(select(func.count(GeographicRelationship.id))) == 5
        assert db.scalar(select(func.count(GeographicAlias.id))) >= 6

        # Search by historical English name, Hindi name, and fuzzy variation
        assert any(e.name_en == "Prayagraj" for e in search_geographic_entities(db, "Allahabad"))
        assert any(e.name_en == "Prayagraj" for e in search_geographic_entities(db, "इलाहाबाद"))
        assert any(e.name_en == "Prayagraj" for e in search_geographic_entities(db, "प्रयागराज"))
        assert any(e.name_en == "Karchhana" for e in search_geographic_entities(db, "Karchana"))


def test_district_portal_html_parsers():
    admin_html = """
    <table>
      <thead><tr><th>S.No.</th><th>Tehsils</th><th>Blocks</th></tr></thead>
      <tbody>
        <tr><td>1.</td><td>Karchhana</td><td>Chaka, Karchhana, Kaundhiyara</td></tr>
        <tr><td>2.</td><td>Sadar</td><td>–</td></tr>
      </tbody>
    </table>
    """
    ents, rels = parse_admin_setup_html(admin_html, "prayagraj", "https://prayagraj.nic.in/administrative-setup/")
    assert any(e.entity_type == "TEHSIL" and e.name_en == "Karchhana" for e in ents)
    assert any(e.entity_type == "TEHSIL" and e.name_en == "Sadar" for e in ents)
    assert any(e.entity_type == "BLOCK" and e.name_en == "Chaka" for e in ents)
    assert not any(e.name_en == "–" for e in ents)
    assert len(rels) >= 5

    blocks_html = """
    <table>
      <tr><th>S.No.</th><th>Block</th><th>Tehsil</th></tr>
      <tr><td>1</td><td>Kaurihar</td><td>Soraon</td></tr>
    </table>
    """
    b_ents, b_rels = parse_development_blocks_html(blocks_html, "prayagraj", "https://prayagraj.nic.in/development-block/")
    assert len(b_ents) == 1
    assert b_ents[0].name_en == "Kaurihar"
    assert len(b_rels) == 2

    const_html = """
    <table>
      <tr><th>S.No.</th><th>Parliamentary Constituency</th><th>Assembly Constituency</th></tr>
      <tr><td>1</td><td>51 – Phulpur</td><td>254 – Phaphamau</td></tr>
    </table>
    """
    c_ents, c_rels = parse_constituencies_html(const_html, "prayagraj", "https://prayagraj.nic.in/list-of-assembly-constituencies/")
    assert len(c_ents) == 2
    assert any(r.relationship_type == "ELECTORAL_OVERLAP" for r in c_rels)

    villages_html = """
    <table>
      <tr><th>S.No.</th><th>Census Code</th><th>Name of the Village</th></tr>
      <tr><td>1</td><td>219056</td><td>Abhay Chandrapur</td></tr>
    </table>
    """
    v_ents, v_rels = parse_tehsil_villages_html(villages_html, "prayagraj", "Karchhana", "https://prayagraj.nic.in/karchhana/")
    assert len(v_ents) == 1
    assert v_ents[0].external_code == "219056"
    assert len(v_rels) == 2
