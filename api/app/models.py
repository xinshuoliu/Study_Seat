from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def now() -> datetime:
    return datetime.now(timezone.utc)


class Spot(Base):
    __tablename__ = "spots"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), index=True)
    type: Mapped[str] = mapped_column(String(30), index=True)  # library, cafe, park, other
    address: Mapped[str | None] = mapped_column(String(300), default=None)
    lat: Mapped[float | None] = mapped_column(Float, default=None)
    lon: Mapped[float | None] = mapped_column(Float, default=None)
    hours: Mapped[str | None] = mapped_column(String(300), default=None)
    osm_id: Mapped[str | None] = mapped_column(String(40), unique=True, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)

    reviews: Mapped[list["Review"]] = relationship(back_populates="spot", cascade="all, delete-orphan")
    checkins: Mapped[list["Checkin"]] = relationship(back_populates="spot", cascade="all, delete-orphan")


class Review(Base):
    __tablename__ = "reviews"
    __table_args__ = (UniqueConstraint("spot_id", "user_id", name="uq_reviews_spot_user"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    spot_id: Mapped[int] = mapped_column(ForeignKey("spots.id"), index=True)
    user_id: Mapped[str] = mapped_column(String(36), index=True)  # Supabase Auth user id
    overall: Mapped[int] = mapped_column(Integer)
    noise: Mapped[int | None] = mapped_column(Integer, default=None)
    wifi: Mapped[int | None] = mapped_column(Integer, default=None)
    outlets: Mapped[int | None] = mapped_column(Integer, default=None)
    seating: Mapped[int | None] = mapped_column(Integer, default=None)
    comfort: Mapped[int | None] = mapped_column(Integer, default=None)
    crowding: Mapped[int | None] = mapped_column(Integer, default=None)
    purchase_required: Mapped[bool | None] = mapped_column(default=None)
    tags: Mapped[list] = mapped_column(JSON, default=list)
    text: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)

    spot: Mapped[Spot] = relationship(back_populates="reviews")


class Checkin(Base):
    """A live 'how busy is it right now' report. Training data for the busyness model later."""

    __tablename__ = "checkins"

    id: Mapped[int] = mapped_column(primary_key=True)
    spot_id: Mapped[int] = mapped_column(ForeignKey("spots.id"), index=True)
    user_id: Mapped[str] = mapped_column(String(36), index=True)
    crowd_level: Mapped[int] = mapped_column(Integer)  # 1 (empty) to 5 (packed)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)

    spot: Mapped[Spot] = relationship(back_populates="checkins")


class Photo(Base):
    __tablename__ = "photos"

    id: Mapped[int] = mapped_column(primary_key=True)
    spot_id: Mapped[int] = mapped_column(ForeignKey("spots.id"), index=True)
    user_id: Mapped[str] = mapped_column(String(36), index=True)
    storage_key: Mapped[str] = mapped_column(String(200))  # path inside the Supabase Storage bucket
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
