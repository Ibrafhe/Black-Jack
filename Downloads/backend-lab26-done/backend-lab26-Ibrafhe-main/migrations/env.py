from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine

from app import models  # noqa: F401  (the tables must be known to Base.metadata)
from app.config import settings
from app.database import Base

if context.config.config_file_name:
    fileConfig(context.config.config_file_name, disable_existing_loggers=False)

engine = create_engine(settings.database_url)

with engine.connect() as connection:
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        render_as_batch=True,      # SQLite cannot change a column in place: alembic copies the table
    )
    with context.begin_transaction():
        context.run_migrations()
