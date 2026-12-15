import os

os.environ["DATABASE_URL"] = "sqlite:///./test_study_seat.db"

from app.db import Base, SessionLocal, engine
from app.models import Spot
from scripts.seed_osm import build_query, insert_rows, parse_elements

SAMPLE = {
    "elements": [
        {"type": "node", "id": 1, "lat": 45.5, "lon": -73.57, "tags": {"amenity": "cafe", "name": "Cafe A", "opening_hours": "Mo-Fr 08:00-18:00", "addr:housenumber": "12", "addr:street": "Rue Sherbrooke", "addr:city": "Montreal"}},
        {"type": "way", "id": 2, "center": {"lat": 45.51, "lon": -73.58}, "tags": {"amenity": "library", "name": "Bibliotheque B"}},
        {"type": "relation", "id": 3, "center": {"lat": 45.52, "lon": -73.59}, "tags": {"leisure": "park", "name": "Parc C"}},
        {"type": "node", "id": 4, "lat": 45.5, "lon": -73.5, "tags": {"amenity": "cafe"}},  # no name: skipped
        {"type": "node", "id": 5, "lat": 45.5, "lon": -73.5, "tags": {"shop": "bakery", "name": "Not a study spot"}},
    ]
}


def test_parse_elements():
    rows = parse_elements(SAMPLE)
    assert [r["osm_id"] for r in rows] == ["node/1", "way/2", "relation/3"]
    assert [r["type"] for r in rows] == ["cafe", "library", "park"]
    assert rows[0]["address"] == "12 Rue Sherbrooke, Montreal" and rows[0]["hours"] == "Mo-Fr 08:00-18:00"
    assert rows[1]["lat"] == 45.51


def test_insert_is_idempotent():
    Base.metadata.drop_all(engine)
    rows = parse_elements(SAMPLE)
    assert insert_rows(rows) == (3, 0)
    assert insert_rows(rows) == (0, 3)
    with SessionLocal() as db:
        assert db.query(Spot).count() == 3


def test_query_mentions_all_types():
    q = build_query((45.0, -74.0, 46.0, -73.0))
    assert "cafe" in q and "library" in q and "park" in q and "45.0,-74.0,46.0,-73.0" in q
