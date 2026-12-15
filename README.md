# Study Seat

Rate and find the best places to study. Students rate libraries, cafes and parks on noise, Wi-Fi, outlets, seating, comfort and crowding, then search for the right spot.

## Goal

A deployed web app, built on free tiers first, that doubles as a portfolio project for AI internships. The app is the product. The AI pieces are layered on top, one phase at a time:

1. Core app: spots, reviews, tags, live "how busy is it" check-ins, filters (this phase)
2. MLOps: Docker, CI/CD with GitHub Actions, MLflow tracking
3. RAG search over reviews ("quiet place near campus with outlets open past 10pm"), with an eval set
4. LoRA-fine-tuned review summarizer
5. PyTorch busyness model with drift monitoring
6. Airflow and PySpark pipelines
7. Move to AWS (ECS Fargate, RDS, S3)
8. Launch on one campus

## Architecture

```
Browser
   |
Next.js front end (web/)  -- Vercel
   |  HTTPS
FastAPI service (api/)    -- Render
   |-- Postgres (Supabase / Neon, pgvector later)
   |-- Model artifacts and files (later)
   |-- LLM API for query parsing and answers (later)

pipelines/  Airflow + PySpark jobs (later, run locally)
ml/         training code and notebooks (later)
infra/      deployment config, Terraform for the AWS move (later)
```

| Folder | Contents |
| --- | --- |
| `web/` | Next.js (TypeScript) front end |
| `api/` | FastAPI backend, SQLAlchemy models, tests |
| `ml/` | Model training and evaluation (empty for now) |
| `pipelines/` | Data pipelines (empty for now) |
| `infra/` | Infrastructure config (empty for now) |

## Run it locally

API (uses SQLite unless `DATABASE_URL` is set):

```
cd api
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
pytest
```

Web:

```
cd web
npm install
npm run dev
```

Environment variables:

| Variable | Used by | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | API | Postgres connection string. Uses a local SQLite file when unset |
| `CORS_ORIGINS` | API | Comma-separated origins allowed to call the API (default `http://localhost:3000`) |
| `PORT` | API Docker image | Port uvicorn listens on (default `8000`) |
| `NEXT_PUBLIC_API_URL` | Web | API address (default `http://localhost:8000`) |

Everything with Postgres: `docker compose up --build`.

## Seed Montreal and the South Shore

Loads cafes, libraries and named parks from OpenStreetMap (Overpass API). Montreal island plus the South Shore by default; Laval comes along with the Montreal box.

```
cd api
python -m scripts.seed_osm                       # Montreal + South Shore
python -m scripts.seed_osm --regions monteregie  # wider Monteregie box
python -m scripts.seed_osm --file overpass.json  # use a saved Overpass response
```

Re-running is safe: spots already present (matched on `osm_id`) are skipped. Point `DATABASE_URL` at Supabase to seed the hosted database. Map data is (c) OpenStreetMap contributors (ODbL); the map shows the credit.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Health check, returns `{"status": "ok"}` |
| GET | `/spots` | List spots. Filters: `q`, `type`, `min_rating`, `tag` (any tag on any review, case-insensitive), `lat`, `lon`, `radius_km` (needs `lat` and `lon`, else 422). Paging: `limit`, `offset` |
| POST | `/spots` | Add a spot |
| GET | `/spots/{id}` | Spot with average ratings, top tags and current crowd level |
| POST, GET | `/spots/{id}/reviews` | Add or list reviews |
| POST | `/spots/{id}/checkins` | Report how busy a spot is (1 to 5) |

## Status

Phase 1 is in progress. The seed script is covered by tests on sample data but has not yet been run against the live Overpass API. Sign-in and photos are not built yet.
