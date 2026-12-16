import math
import os
import uuid
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi import Depends, FastAPI, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import models, schemas, storage
from .auth import current_user_id
from .db import get_db

# Bring the database up to the latest schema on startup (creates the tables on a fresh database).
command.upgrade(Config(str(Path(__file__).resolve().parent.parent / "alembic.ini")), "head")

app = FastAPI(title="Study Seat API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:3000").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)

RATING_FIELDS = ["overall", "noise", "wifi", "outlets", "seating", "comfort", "crowding"]
CROWD_WINDOW = timedelta(hours=2)
MAX_PHOTO_BYTES = 5 * 1024 * 1024
# Allowed photo types: content type -> (file extension, bytes the file must start with).
PHOTO_TYPES = {
    "image/jpeg": ("jpg", b"\xff\xd8\xff"),
    "image/png": ("png", b"\x89PNG\r\n\x1a\n"),
    "image/webp": ("webp", b"RIFF"),
}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def summarize_many(db: Session, spots: list[models.Spot], with_tags: bool = True) -> list[schemas.SpotOut]:
    """Build SpotOut for many spots with a fixed number of queries, however many spots there are."""
    ids = [s.id for s in spots]
    stats: dict[int, tuple] = {}
    crowd: dict[int, float] = {}
    tags: dict[int, Counter] = {}
    if ids:
        aggs = [models.Review.spot_id, func.count(models.Review.id)] + [
            func.avg(getattr(models.Review, f)) for f in RATING_FIELDS
        ]
        for row in db.execute(select(*aggs).where(models.Review.spot_id.in_(ids)).group_by(models.Review.spot_id)):
            stats[row[0]] = row[1:]
        since = datetime.now(timezone.utc) - CROWD_WINDOW
        crowd_rows = db.execute(
            select(models.Checkin.spot_id, func.avg(models.Checkin.crowd_level))
            .where(models.Checkin.spot_id.in_(ids), models.Checkin.created_at >= since)
            .group_by(models.Checkin.spot_id)
        )
        crowd = {spot_id: float(avg) for spot_id, avg in crowd_rows}
        if with_tags:
            for spot_id, tag_list in db.execute(
                select(models.Review.spot_id, models.Review.tags).where(models.Review.spot_id.in_(ids))
            ):
                tags.setdefault(spot_id, Counter()).update(tag_list)

    out = []
    for spot in spots:
        item = schemas.SpotOut.model_validate(spot)
        row = stats.get(spot.id)
        if row:
            item.review_count = row[0]
            for field, value in zip(RATING_FIELDS, row[1:]):
                setattr(item, f"avg_{field}", round(float(value), 2) if value is not None else None)
        if spot.id in tags:
            item.top_tags = [t for t, _ in tags[spot.id].most_common(5)]
        if spot.id in crowd:
            item.current_crowd = round(crowd[spot.id], 2)
        out.append(item)
    return out


def summarize(db: Session, spot: models.Spot) -> schemas.SpotOut:
    return summarize_many(db, [spot])[0]


def get_spot_or_404(db: Session, spot_id: int) -> models.Spot:
    spot = db.get(models.Spot, spot_id)
    if spot is None:
        raise HTTPException(404, "Spot not found")
    return spot


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/spots", response_model=schemas.SpotOut, status_code=201)
def create_spot(body: schemas.SpotCreate, db: Session = Depends(get_db)):
    if body.osm_id and db.scalar(select(models.Spot).where(models.Spot.osm_id == body.osm_id)):
        raise HTTPException(409, "A spot with this osm_id already exists")
    spot = models.Spot(**body.model_dump())
    db.add(spot)
    db.commit()
    return summarize(db, spot)


@app.get("/spots", response_model=list[schemas.SpotOut])
def list_spots(
    q: str | None = None,
    type: schemas.SpotType | None = None,
    min_rating: float | None = Query(default=None, ge=1, le=5),
    tag: str | None = None,
    lat: float | None = Query(default=None, ge=-90, le=90),
    lon: float | None = Query(default=None, ge=-180, le=180),
    radius_km: float | None = Query(default=None, gt=0),
    limit: int = Query(default=50, ge=1, le=5000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    if radius_km is not None and (lat is None or lon is None):
        raise HTTPException(422, "radius_km needs both lat and lon")
    avg = (
        select(models.Review.spot_id, func.avg(models.Review.overall).label("avg"))
        .group_by(models.Review.spot_id)
        .subquery()
    )
    stmt = select(models.Spot).outerjoin(avg, avg.c.spot_id == models.Spot.id)
    if q:
        stmt = stmt.where(models.Spot.name.ilike(f"%{q}%"))
    if type:
        stmt = stmt.where(models.Spot.type == type)
    if lat is not None and lon is not None and radius_km is not None:
        # Cheap bounding box in SQL first; the exact distance filter runs below.
        dlat = radius_km / 111.0
        dlon = radius_km / (111.0 * max(math.cos(math.radians(lat)), 0.01))
        stmt = stmt.where(
            models.Spot.lat.between(lat - dlat, lat + dlat), models.Spot.lon.between(lon - dlon, lon + dlon)
        )
    if tag and tag.strip():
        # Reviews store tags lowercased; match on every review tag, not just a spot's top five.
        wanted = tag.strip().lower()
        tagged = {sid for sid, tags in db.execute(select(models.Review.spot_id, models.Review.tags)) if wanted in tags}
        stmt = stmt.where(models.Spot.id.in_(tagged))
    if min_rating is not None:
        stmt = stmt.where(avg.c.avg >= min_rating)
    if lat is None or lon is None:
        # Sort and page in SQL, so only one page of spots gets summarized.
        stmt = stmt.order_by(avg.c.avg.is_(None), func.round(avg.c.avg, 2).desc(), models.Spot.name)
        return summarize_many(db, db.scalars(stmt.offset(offset).limit(limit)).all())
    # Distance is computed in Python, but only on spot rows; ratings are summarized for the page alone.
    spots = db.scalars(stmt).all()
    dist = {s.id: haversine_km(lat, lon, s.lat, s.lon) for s in spots if s.lat is not None and s.lon is not None}
    if radius_km is not None:
        spots = [s for s in spots if s.id in dist and dist[s.id] <= radius_km]
    spots.sort(key=lambda s: (s.id not in dist, dist.get(s.id, 0)))
    results = summarize_many(db, spots[offset : offset + limit])
    for s in results:
        if s.id in dist:
            s.distance_km = round(dist[s.id], 2)
    return results


@app.get("/spots/{spot_id}", response_model=schemas.SpotOut)
def get_spot(spot_id: int, db: Session = Depends(get_db)):
    return summarize(db, get_spot_or_404(db, spot_id))


@app.post("/spots/{spot_id}/reviews", response_model=schemas.ReviewOut, status_code=201)
def create_review(
    spot_id: int,
    body: schemas.ReviewCreate,
    db: Session = Depends(get_db),
    user_id: str = Depends(current_user_id),
):
    get_spot_or_404(db, spot_id)
    data = body.model_dump()
    data["tags"] = sorted({t.strip().lower() for t in data["tags"] if t.strip()})
    review = models.Review(spot_id=spot_id, user_id=user_id, **data)
    db.add(review)
    try:
        db.commit()
    except IntegrityError:  # the unique (spot, user) constraint
        db.rollback()
        raise HTTPException(409, "You have already reviewed this spot")
    return review


@app.get("/spots/{spot_id}/reviews", response_model=list[schemas.ReviewOut])
def list_reviews(spot_id: int, db: Session = Depends(get_db)):
    get_spot_or_404(db, spot_id)
    stmt = select(models.Review).where(models.Review.spot_id == spot_id).order_by(models.Review.created_at.desc())
    return db.scalars(stmt).all()


@app.post("/spots/{spot_id}/checkins", response_model=schemas.CheckinOut, status_code=201)
def create_checkin(
    spot_id: int,
    body: schemas.CheckinCreate,
    db: Session = Depends(get_db),
    user_id: str = Depends(current_user_id),
):
    get_spot_or_404(db, spot_id)
    checkin = models.Checkin(spot_id=spot_id, user_id=user_id, crowd_level=body.crowd_level)
    db.add(checkin)
    db.commit()
    return checkin


def photo_out(photo: models.Photo) -> schemas.PhotoOut:
    return schemas.PhotoOut(
        id=photo.id, spot_id=photo.spot_id, url=storage.public_url(photo.storage_key), created_at=photo.created_at
    )


@app.post("/spots/{spot_id}/photos", response_model=schemas.PhotoOut, status_code=201)
def create_photo(
    spot_id: int,
    file: UploadFile,
    db: Session = Depends(get_db),
    user_id: str = Depends(current_user_id),
):
    get_spot_or_404(db, spot_id)
    if file.content_type not in PHOTO_TYPES:
        raise HTTPException(415, "Photos must be JPEG, PNG or WebP")
    data = file.file.read(MAX_PHOTO_BYTES + 1)
    if len(data) > MAX_PHOTO_BYTES:
        raise HTTPException(413, "Photos can be at most 5 MB")
    extension, signature = PHOTO_TYPES[file.content_type]
    if not data.startswith(signature) or (extension == "webp" and data[8:12] != b"WEBP"):
        raise HTTPException(415, "The file is not a valid image of its declared type")
    key = f"{spot_id}/{uuid.uuid4().hex}.{extension}"
    try:
        storage.upload(key, data, file.content_type)
    except storage.StorageError as e:
        raise HTTPException(502, str(e))
    photo = models.Photo(spot_id=spot_id, user_id=user_id, storage_key=key)
    db.add(photo)
    db.commit()
    return photo_out(photo)


@app.get("/spots/{spot_id}/photos", response_model=list[schemas.PhotoOut])
def list_photos(spot_id: int, db: Session = Depends(get_db)):
    get_spot_or_404(db, spot_id)
    stmt = select(models.Photo).where(models.Photo.spot_id == spot_id).order_by(models.Photo.created_at.desc())
    return [photo_out(p) for p in db.scalars(stmt).all()]
