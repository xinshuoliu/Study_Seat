from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Rating = Annotated[int, Field(ge=1, le=5)]
SpotType = Literal["library", "cafe", "park", "other"]


class SpotCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    type: SpotType
    address: str | None = None
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    hours: str | None = None
    osm_id: str | None = None


class ReviewCreate(BaseModel):
    overall: Rating
    noise: Rating | None = None
    wifi: Rating | None = None
    outlets: Rating | None = None
    seating: Rating | None = None
    comfort: Rating | None = None
    crowding: Rating | None = None
    purchase_required: bool | None = None
    tags: list[str] = Field(default_factory=list, max_length=10)
    text: str | None = Field(default=None, max_length=2000)


class ReviewOut(ReviewCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    spot_id: int
    created_at: datetime


class CheckinCreate(BaseModel):
    crowd_level: Rating


class CheckinOut(CheckinCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    spot_id: int
    created_at: datetime


class PhotoOut(BaseModel):
    id: int
    spot_id: int
    url: str
    created_at: datetime


class SpotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    type: str
    address: str | None
    lat: float | None
    lon: float | None
    hours: str | None
    review_count: int = 0
    avg_overall: float | None = None
    avg_noise: float | None = None
    avg_wifi: float | None = None
    avg_outlets: float | None = None
    avg_seating: float | None = None
    avg_comfort: float | None = None
    avg_crowding: float | None = None
    top_tags: list[str] = []
    current_crowd: float | None = None  # average of check-ins from the last 2 hours
    distance_km: float | None = None
