from alembic import context
from sqlalchemy import create_engine

from app import models  # noqa: F401  (registers the tables on Base.metadata)
from app.db import Base, engine

config = context.config
target_metadata = Base.metadata


def run_migrations_online() -> None:
    # Tests point sqlalchemy.url at a scratch database; otherwise use the app's own engine (DATABASE_URL).
    url = config.get_main_option("sqlalchemy.url")
    connectable = create_engine(url) if url else engine
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, render_as_batch=True)
        with context.begin_transaction():
            context.run_migrations()


run_migrations_online()
