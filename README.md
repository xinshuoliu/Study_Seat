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
| `SUPABASE_URL` | API | Your Supabase project URL (`https://<ref>.supabase.co`). Needed to verify sign-in tokens and to build photo URLs. Without it, writing reviews, check-ins and photos returns 503 |
| `SUPABASE_SECRET_KEY` | API | Supabase secret key (`sb_secret_...`), used only to upload photos. Never expose it to the browser |
| `NEXT_PUBLIC_API_URL` | Web | API address (default `http://localhost:8000`) |
| `NEXT_PUBLIC_SUPABASE_URL` | Web | Same project URL as `SUPABASE_URL`. Without it the site works for browsing but nobody can sign in |
| `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` | Web | Supabase publishable key (`sb_publishable_...`), safe for the browser |

Everything with Postgres: `docker compose up --build`.

The database schema is managed with Alembic (`api/alembic/`). The API runs `alembic upgrade head` on startup, so a fresh database gets all tables and an existing one is brought up to date. After changing `app/models.py`, add a migration with `alembic revision --autogenerate -m "what changed"` from `api/` and review it before committing. `tests/test_migrations.py` fails if the migrations and the models disagree.

## Set up sign-in and photos

Sign-in uses Supabase Auth with Google. Do this once per Supabase project:

1. **Google:** in Google Cloud Console create an OAuth client (type Web application). Add `https://<ref>.supabase.co/auth/v1/callback` as an authorized redirect URI.
2. **Supabase, Authentication, Sign In / Providers:** enable Google and paste the client ID and secret.
3. **Supabase, Authentication, URL Configuration:** set Site URL to the Vercel address, and add it (and `http://localhost:3000` for local work) to the redirect URLs.
4. **Supabase, Storage:** create a **public** bucket named `photos`.
5. **Render:** set `SUPABASE_URL` and `SUPABASE_SECRET_KEY`. **Vercel:** set `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`, then redeploy (they are baked in at build time).

Reviews, check-ins and photos need a signed-in user; browsing and adding spots stay public. Each user can write one review per spot. The first deploy of the sign-in migration deletes any reviews and check-ins made before sign-in existed, because they have no owner.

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
| POST, GET | `/spots/{id}/reviews` | Add or list reviews. Adding needs sign-in (`Authorization: Bearer <Supabase token>`); one review per user per spot, else 409 |
| POST | `/spots/{id}/checkins` | Report how busy a spot is (1 to 5). Needs sign-in |
| POST, GET | `/spots/{id}/photos` | Upload or list photos. Uploading needs sign-in; JPEG, PNG or WebP up to 5 MB (else 415 or 413) |

## Status

Phase 1 is built and deployed: the API runs on Render, the web app on Vercel, and the database on Supabase, seeded with about 3,900 places from OpenStreetMap. Sign-in (Google through Supabase Auth) and photo upload are covered by tests, but the Google and Supabase Storage setup above has to be done in the dashboards before they work on the live site. The migrations have been tested on SQLite only. Next: a first batch of real reviews for one campus.
