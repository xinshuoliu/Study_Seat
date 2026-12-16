import os
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite:///./test_study_seat.db"

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, text

from app.db import Base

API_DIR = Path(__file__).resolve().parent.parent


def config_for(url: str) -> Config:
    cfg = Config(str(API_DIR / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", url)
    return cfg


def test_migrated_schema_matches_models(tmp_path):
    url = f"sqlite:///{tmp_path / 'm.db'}"
    command.upgrade(config_for(url), "head")
    with create_engine(url).connect() as conn:
        assert compare_metadata(MigrationContext.configure(conn), Base.metadata) == []


def test_upgrade_from_baseline_deletes_ownerless_rows_and_keeps_spots(tmp_path):
    url = f"sqlite:///{tmp_path / 'm.db'}"
    cfg = config_for(url)
    command.upgrade(cfg, "0001")
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO spots (id, name, type, created_at) VALUES (1, 'S', 'cafe', '2026-01-01')"))
        conn.execute(text("INSERT INTO reviews (spot_id, overall, tags, created_at) VALUES (1, 4, '[]', '2026-01-01')"))
        conn.execute(text("INSERT INTO checkins (spot_id, crowd_level, created_at) VALUES (1, 3, '2026-01-01')"))

    command.upgrade(cfg, "head")

    with engine.connect() as conn:
        count = lambda table: conn.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar()
        assert (count("spots"), count("reviews"), count("checkins"), count("photos")) == (1, 0, 0, 0)


def test_upgrade_is_safe_on_a_database_already_built_from_the_models(tmp_path):
    # The seed script and old startup code create tables straight from the models, with no alembic_version.
    url = f"sqlite:///{tmp_path / 'm.db'}"
    Base.metadata.create_all(create_engine(url))
    command.upgrade(config_for(url), "head")
    command.upgrade(config_for(url), "head")
