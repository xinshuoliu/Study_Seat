import os

os.environ["DATABASE_URL"] = "sqlite:///./test_study_seat.db"

import pytest
from fastapi.testclient import TestClient

from app import main
from app.db import Base, SessionLocal, engine
from app.main import app
from app.models import Review


@pytest.fixture()
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return TestClient(app)


def make_spot(client, **kw):
    body = {"name": "Main Library", "type": "library", "lat": 45.50, "lon": -73.57, **kw}
    r = client.post("/spots", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_create_and_get_spot(client):
    spot = make_spot(client)
    assert spot["review_count"] == 0 and spot["avg_overall"] is None
    assert client.get(f"/spots/{spot['id']}").json()["name"] == "Main Library"
    assert client.get("/spots/999").status_code == 404


def test_duplicate_osm_id_rejected(client):
    make_spot(client, osm_id="node/1")
    assert client.post("/spots", json={"name": "X", "type": "cafe", "osm_id": "node/1"}).status_code == 409


def test_review_averages_and_tags(client):
    spot = make_spot(client)
    for overall, noise, tags in [(5, 1, ["Quiet", "late night"]), (3, 3, ["quiet"])]:
        r = client.post(f"/spots/{spot['id']}/reviews", json={"overall": overall, "noise": noise, "tags": tags})
        assert r.status_code == 201
    out = client.get(f"/spots/{spot['id']}").json()
    assert out["review_count"] == 2
    assert out["avg_overall"] == 4.0 and out["avg_noise"] == 2.0
    assert out["top_tags"][0] == "quiet"
    assert len(client.get(f"/spots/{spot['id']}/reviews").json()) == 2


def test_rating_validation(client):
    spot = make_spot(client)
    assert client.post(f"/spots/{spot['id']}/reviews", json={"overall": 6}).status_code == 422
    assert client.post(f"/spots/{spot['id']}/checkins", json={"crowd_level": 0}).status_code == 422


def test_checkin_sets_current_crowd(client):
    spot = make_spot(client)
    client.post(f"/spots/{spot['id']}/checkins", json={"crowd_level": 2})
    client.post(f"/spots/{spot['id']}/checkins", json={"crowd_level": 4})
    assert client.get(f"/spots/{spot['id']}").json()["current_crowd"] == 3.0


def test_filters(client):
    lib = make_spot(client)
    cafe = make_spot(client, name="Far Cafe", type="cafe", lat=46.50, lon=-73.57)
    client.post(f"/spots/{lib['id']}/reviews", json={"overall": 5, "tags": ["free"]})
    client.post(f"/spots/{cafe['id']}/reviews", json={"overall": 2})

    assert [s["name"] for s in client.get("/spots?type=cafe").json()] == ["Far Cafe"]
    assert [s["name"] for s in client.get("/spots?min_rating=4").json()] == ["Main Library"]
    assert [s["name"] for s in client.get("/spots?tag=free").json()] == ["Main Library"]
    assert [s["name"] for s in client.get("/spots?q=far").json()] == ["Far Cafe"]

    near = client.get("/spots?lat=45.5&lon=-73.57&radius_km=5").json()
    assert [s["name"] for s in near] == ["Main Library"] and near[0]["distance_km"] == 0.0
    ordered = client.get("/spots?lat=45.5&lon=-73.57").json()
    assert [s["name"] for s in ordered] == ["Main Library", "Far Cafe"]


def test_tag_filter_matches_any_tag_not_just_top_five(client):
    spot = make_spot(client)
    other = make_spot(client, name="Other")
    for _ in range(5):
        client.post(f"/spots/{spot['id']}/reviews", json={"overall": 4, "tags": ["a", "b", "c", "d", "e"]})
    client.post(f"/spots/{spot['id']}/reviews", json={"overall": 4, "tags": ["Rare"]})
    client.post(f"/spots/{other['id']}/reviews", json={"overall": 4, "tags": ["a"]})
    assert "rare" not in client.get(f"/spots/{spot['id']}").json()["top_tags"]

    assert [s["name"] for s in client.get("/spots?tag=rare").json()] == ["Main Library"]
    assert [s["name"] for s in client.get("/spots?tag=%20RARE%20").json()] == ["Main Library"]
    assert client.get("/spots?tag=missing").json() == []


def test_radius_without_location_is_rejected(client):
    assert client.get("/spots?radius_km=5").status_code == 422
    assert client.get("/spots?lat=45.5&radius_km=5").status_code == 422
    assert client.get("/spots?lat=45.5&lon=-73.57&radius_km=5").status_code == 200


def test_min_rating_uses_unrounded_average(client):
    spot = make_spot(client)
    with SessionLocal() as db:
        # 200 fours and one three: average 3.99502..., which displays as 4.0 but is below 4.
        db.add_all([Review(spot_id=spot["id"], overall=4) for _ in range(200)] + [Review(spot_id=spot["id"], overall=3)])
        db.commit()
    assert client.get(f"/spots/{spot['id']}").json()["avg_overall"] == 4.0
    assert client.get("/spots?min_rating=4").json() == []
    assert len(client.get("/spots?min_rating=3.9").json()) == 1


def test_paging_summarizes_only_the_page_and_keeps_rating_order(client, monkeypatch):
    for i in range(7):
        spot = make_spot(client, name=f"Spot {i}")
        client.post(f"/spots/{spot['id']}/reviews", json={"overall": 1 + i % 5})
    make_spot(client, name="Unrated")

    sizes = []
    real = main.summarize_many
    monkeypatch.setattr(main, "summarize_many", lambda db, spots, **kw: (sizes.append(len(spots)), real(db, spots, **kw))[1])
    pages = [client.get(f"/spots?limit=3&offset={o}").json() for o in (0, 3, 6)]

    assert sizes == [3, 3, 2]
    ratings = [s["avg_overall"] for page in pages for s in page]
    assert ratings == [5, 4, 3, 2, 2, 1, 1, None]
    assert pages[2][-1]["name"] == "Unrated"


def test_missing_spot_returns_404_for_reviews_and_checkins(client):
    assert client.post("/spots/999/reviews", json={"overall": 3}).status_code == 404
    assert client.get("/spots/999/reviews").status_code == 404
    assert client.post("/spots/999/checkins", json={"crowd_level": 3}).status_code == 404


def test_paging_and_many_spots(client):
    for i in range(7):
        make_spot(client, name=f"Spot {i}")
    page1 = client.get("/spots?limit=3").json()
    page2 = client.get("/spots?limit=3&offset=3").json()
    page3 = client.get("/spots?limit=3&offset=6").json()
    names = [s["name"] for s in page1 + page2 + page3]
    assert len(names) == 7 and len(set(names)) == 7
