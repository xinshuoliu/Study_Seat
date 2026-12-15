"""Seed the database with cafes, libraries and named parks from OpenStreetMap.

Usage (from the api/ folder):
    python -m scripts.seed_osm                      # Montreal island + South Shore
    python -m scripts.seed_osm --regions montreal   # one region
    python -m scripts.seed_osm --regions monteregie # wider Monteregie box (bigger, slower)
    python -m scripts.seed_osm --file overpass.json # load a saved Overpass response instead

Safe to re-run: spots are matched on osm_id, so existing ones are skipped.
Data (c) OpenStreetMap contributors, ODbL. Show that credit on the map.
"""

import argparse
import json
import sys
import time
import urllib.parse
import urllib.request

from sqlalchemy import select

from app.db import Base, SessionLocal, engine
from app.models import Spot

OVERPASS_URLS = ["https://overpass-api.de/api/interpreter"]

# (south, west, north, east). The Montreal box also takes in Laval.
REGIONS = {
    "montreal": (45.41, -73.98, 45.71, -73.47),
    "south_shore": (45.30, -73.80, 45.55, -73.15),
    "monteregie": (45.00, -74.40, 45.75, -72.60),
}
DEFAULT_REGIONS = ["montreal", "south_shore"]


def build_query(bbox: tuple[float, float, float, float]) -> str:
    box = ",".join(str(v) for v in bbox)
    return (
        "[out:json][timeout:240];("
        f'nwr["amenity"="cafe"]["name"]({box});'
        f'nwr["amenity"="library"]["name"]({box});'
        f'nwr["leisure"="park"]["name"]({box});'
        ");out center tags;"
    )


def spot_type(tags: dict) -> str | None:
    if tags.get("amenity") == "cafe":
        return "cafe"
    if tags.get("amenity") == "library":
        return "library"
    if tags.get("leisure") == "park":
        return "park"
    return None


def parse_elements(data: dict) -> list[dict]:
    """Turn an Overpass JSON response into spot rows. Pure function, no network or database."""
    rows = []
    for el in data.get("elements", []):
        tags = el.get("tags", {})
        kind = spot_type(tags)
        name = tags.get("name")
        lat = el.get("lat") or el.get("center", {}).get("lat")
        lon = el.get("lon") or el.get("center", {}).get("lon")
        if not kind or not name or lat is None or lon is None:
            continue
        street = " ".join(p for p in [tags.get("addr:housenumber"), tags.get("addr:street")] if p)
        address = ", ".join(p for p in [street, tags.get("addr:city")] if p) or None
        rows.append(
            {
                "name": name[:200],
                "type": kind,
                "address": address[:300] if address else None,
                "lat": lat,
                "lon": lon,
                "hours": tags.get("opening_hours", "")[:300] or None,
                "osm_id": f"{el['type']}/{el['id']}",
            }
        )
    return rows


def fetch(bbox: tuple[float, float, float, float]) -> dict:
    body = urllib.parse.urlencode({"data": build_query(bbox)}).encode()
    last_error = None
    for attempt in range(3):
        for url in OVERPASS_URLS:
            try:
                req = urllib.request.Request(url, data=body, headers={"User-Agent": "study-seat-seed/0.1"})
                with urllib.request.urlopen(req, timeout=300) as resp:
                    return json.load(resp)
            except Exception as e:  # network errors and Overpass 429/504 are all worth a retry
                last_error = e
                time.sleep(10 * (attempt + 1))
    raise SystemExit(f"Overpass request failed: {last_error}")


def insert_rows(rows: list[dict]) -> tuple[int, int]:
    Base.metadata.create_all(engine)
    added = skipped = 0
    with SessionLocal() as db:
        known = set(db.scalars(select(Spot.osm_id).where(Spot.osm_id.is_not(None))))
        for row in rows:
            if row["osm_id"] in known:
                skipped += 1
                continue
            known.add(row["osm_id"])
            db.add(Spot(**row))
            added += 1
        db.commit()
    return added, skipped


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--regions", nargs="+", choices=sorted(REGIONS), default=DEFAULT_REGIONS)
    ap.add_argument("--file", help="Load a saved Overpass JSON response instead of calling the API")
    args = ap.parse_args(argv)

    rows: list[dict] = []
    if args.file:
        with open(args.file) as f:
            rows = parse_elements(json.load(f))
    else:
        for region in args.regions:
            print(f"Fetching {region}...", file=sys.stderr)
            region_rows = parse_elements(fetch(REGIONS[region]))
            print(f"  {len(region_rows)} places", file=sys.stderr)
            rows.extend(region_rows)
    added, skipped = insert_rows(rows)
    print(f"Added {added} spots, skipped {skipped} already present.")


if __name__ == "__main__":
    main()
