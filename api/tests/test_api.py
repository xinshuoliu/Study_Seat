import os
import time

os.environ["DATABASE_URL"] = "sqlite:///./test_study_seat.db"
os.environ["SUPABASE_URL"] = "https://test.supabase.co"

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from app import auth, main, storage
from app.db import Base, SessionLocal, engine
from app.main import app
from app.models import Review

SIGNING_KEY = ec.generate_private_key(ec.SECP256R1())
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


@pytest.fixture()
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return TestClient(app)


@pytest.fixture(autouse=True)
def fake_supabase_key(monkeypatch):
    """Tokens in these tests are signed with SIGNING_KEY; stand in for Supabase's published public key."""
    monkeypatch.setattr(auth, "signing_key", lambda token: SIGNING_KEY.public_key())


def token_for(user="u1", key=SIGNING_KEY, **claims):
    payload = {
        "sub": user,
        "aud": "authenticated",
        "iss": "https://test.supabase.co/auth/v1",
        "exp": int(time.time()) + 3600,
        **claims,
    }
    return jwt.encode(payload, key, algorithm="ES256")


def as_user(user="u1", **kw):
    return {"Authorization": f"Bearer {token_for(user, **kw)}"}


def make_spot(client, **kw):
    body = {"name": "Main Library", "type": "library", "lat": 45.50, "lon": -73.57, **kw}
    r = client.post("/spots", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def post_review(client, spot_id, user="u1", **body):
    return client.post(f"/spots/{spot_id}/reviews", json={"overall": 4, **body}, headers=as_user(user))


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
    for user, overall, noise, tags in [("u1", 5, 1, ["Quiet", "late night"]), ("u2", 3, 3, ["quiet"])]:
        r = post_review(client, spot["id"], user, overall=overall, noise=noise, tags=tags)
        assert r.status_code == 201
    out = client.get(f"/spots/{spot['id']}").json()
    assert out["review_count"] == 2
    assert out["avg_overall"] == 4.0 and out["avg_noise"] == 2.0
    assert out["top_tags"][0] == "quiet"
    assert len(client.get(f"/spots/{spot['id']}/reviews").json()) == 2


def test_rating_validation(client):
    spot = make_spot(client)
    assert post_review(client, spot["id"], overall=6).status_code == 422
    assert client.post(f"/spots/{spot['id']}/checkins", json={"crowd_level": 0}, headers=as_user()).status_code == 422


def test_checkin_sets_current_crowd(client):
    spot = make_spot(client)
    client.post(f"/spots/{spot['id']}/checkins", json={"crowd_level": 2}, headers=as_user("u1"))
    client.post(f"/spots/{spot['id']}/checkins", json={"crowd_level": 4}, headers=as_user("u2"))
    assert client.get(f"/spots/{spot['id']}").json()["current_crowd"] == 3.0


def test_writes_need_a_valid_sign_in(client):
    spot = make_spot(client)
    review, checkin = {"overall": 4}, {"crowd_level": 3}
    photo = {"file": ("a.png", PNG, "image/png")}
    paths = [
        (f"/spots/{spot['id']}/reviews", {"json": review}),
        (f"/spots/{spot['id']}/checkins", {"json": checkin}),
        (f"/spots/{spot['id']}/photos", {"files": photo}),
    ]
    other_key = ec.generate_private_key(ec.SECP256R1())
    bad_headers = [
        {},
        {"Authorization": "Bearer not-a-token"},
        {"Authorization": f"Basic {token_for()}"},
        as_user(exp=int(time.time()) - 10),
        as_user(aud="anon"),
        as_user(iss="https://evil.example/auth/v1"),
        as_user(key=other_key),
    ]
    for path, kw in paths:
        for headers in bad_headers:
            assert client.post(path, headers=headers, **kw).status_code == 401, (path, headers)
    assert client.get(f"/spots/{spot['id']}").json()["review_count"] == 0


def test_sign_in_not_configured_returns_503(client, monkeypatch):
    spot = make_spot(client)
    monkeypatch.delenv("SUPABASE_URL")
    assert client.post(f"/spots/{spot['id']}/checkins", json={"crowd_level": 3}, headers=as_user()).status_code == 503


def test_one_review_per_user_per_spot(client):
    a, b = make_spot(client), make_spot(client, name="Cafe", type="cafe")
    assert post_review(client, a["id"], "u1").status_code == 201
    assert post_review(client, a["id"], "u1", overall=1).status_code == 409
    assert post_review(client, a["id"], "u2").status_code == 201  # another user, same spot
    assert post_review(client, b["id"], "u1").status_code == 201  # same user, another spot
    assert client.get(f"/spots/{a['id']}").json()["review_count"] == 2


def test_filters(client):
    lib = make_spot(client)
    cafe = make_spot(client, name="Far Cafe", type="cafe", lat=46.50, lon=-73.57)
    post_review(client, lib["id"], overall=5, tags=["free"])
    post_review(client, cafe["id"], overall=2)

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
    for i in range(5):
        post_review(client, spot["id"], f"u{i}", tags=["a", "b", "c", "d", "e"])
    post_review(client, spot["id"], "u5", tags=["Rare"])
    post_review(client, other["id"], tags=["a"])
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
        overalls = [4] * 200 + [3]
        db.add_all([Review(spot_id=spot["id"], user_id=f"u{i}", overall=o) for i, o in enumerate(overalls)])
        db.commit()
    assert client.get(f"/spots/{spot['id']}").json()["avg_overall"] == 4.0
    assert client.get("/spots?min_rating=4").json() == []
    assert len(client.get("/spots?min_rating=3.9").json()) == 1


def test_paging_summarizes_only_the_page_and_keeps_rating_order(client, monkeypatch):
    for i in range(7):
        spot = make_spot(client, name=f"Spot {i}")
        post_review(client, spot["id"], overall=1 + i % 5)
    make_spot(client, name="Unrated")

    sizes = []
    real = main.summarize_many
    monkeypatch.setattr(main, "summarize_many", lambda db, spots, **kw: (sizes.append(len(spots)), real(db, spots, **kw))[1])
    pages = [client.get(f"/spots?limit=3&offset={o}").json() for o in (0, 3, 6)]

    assert sizes == [3, 3, 2]
    ratings = [s["avg_overall"] for page in pages for s in page]
    assert ratings == [5, 4, 3, 2, 2, 1, 1, None]
    assert pages[2][-1]["name"] == "Unrated"


def test_missing_spot_returns_404_for_reviews_checkins_and_photos(client):
    assert post_review(client, 999).status_code == 404
    assert client.get("/spots/999/reviews").status_code == 404
    assert client.post("/spots/999/checkins", json={"crowd_level": 3}, headers=as_user()).status_code == 404
    assert client.post("/spots/999/photos", files={"file": ("a.png", PNG, "image/png")}, headers=as_user()).status_code == 404
    assert client.get("/spots/999/photos").status_code == 404


def test_paging_and_many_spots(client):
    for i in range(7):
        make_spot(client, name=f"Spot {i}")
    page1 = client.get("/spots?limit=3").json()
    page2 = client.get("/spots?limit=3&offset=3").json()
    page3 = client.get("/spots?limit=3&offset=6").json()
    names = [s["name"] for s in page1 + page2 + page3]
    assert len(names) == 7 and len(set(names)) == 7


@pytest.fixture()
def uploads(monkeypatch):
    """Record uploads instead of calling Supabase Storage."""
    sent = []
    monkeypatch.setattr(storage, "upload", lambda key, data, content_type: sent.append((key, data, content_type)))
    return sent


def upload_photo(client, spot_id, data=PNG, content_type="image/png", user="u1"):
    return client.post(
        f"/spots/{spot_id}/photos", files={"file": ("photo", data, content_type)}, headers=as_user(user)
    )


def test_photo_upload_and_list(client, uploads):
    spot = make_spot(client)
    r = upload_photo(client, spot["id"])
    assert r.status_code == 201, r.text
    photo = r.json()
    key, data, content_type = uploads[0]
    assert key.startswith(f"{spot['id']}/") and key.endswith(".png") and data == PNG and content_type == "image/png"
    assert photo["url"] == f"https://test.supabase.co/storage/v1/object/public/photos/{key}"
    listed = client.get(f"/spots/{spot['id']}/photos").json()
    assert [(p["id"], p["url"]) for p in listed] == [(photo["id"], photo["url"])]


def test_photo_type_and_size_limits(client, uploads, monkeypatch):
    spot = make_spot(client)
    assert upload_photo(client, spot["id"], b"GIF89a...", "image/gif").status_code == 415
    assert upload_photo(client, spot["id"], b"<html>", "image/png").status_code == 415  # labelled png, not a png
    assert upload_photo(client, spot["id"], b"RIFF" + b"0" * 4 + b"WAVE", "image/webp").status_code == 415
    assert upload_photo(client, spot["id"], b"RIFF" + b"0" * 4 + b"WEBP" + b"0" * 8, "image/webp").status_code == 201
    monkeypatch.setattr(main, "MAX_PHOTO_BYTES", 40)
    assert upload_photo(client, spot["id"], PNG + b"0" * 10).status_code == 413
    assert len(uploads) == 1


def test_photo_storage_failure_returns_502_and_saves_nothing(client, monkeypatch):
    spot = make_spot(client)

    def fail(key, data, content_type):
        raise storage.StorageError("Upload failed")

    monkeypatch.setattr(storage, "upload", fail)
    assert upload_photo(client, spot["id"]).status_code == 502
    assert client.get(f"/spots/{spot['id']}/photos").json() == []
