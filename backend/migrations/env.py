import os
from alembic import context
from sqlalchemy import create_engine, text
from app.database import Base, url as database_url

config = context.config
url = os.getenv('DATABASE_URL') or database_url or config.get_main_option('sqlalchemy.url')
if context.is_offline_mode():
    context.configure(url=url, target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    with create_engine(url).connect() as connection:
        postgres = connection.dialect.name == 'postgresql'
        if postgres:
            connection.execute(text("SELECT pg_advisory_lock(hashtextextended('cortex-migrations', 0))"))
            connection.commit()
        try:
            context.configure(connection=connection, target_metadata=Base.metadata)
            with context.begin_transaction():
                context.run_migrations()
        finally:
            if postgres:
                connection.execute(text("SELECT pg_advisory_unlock(hashtextextended('cortex-migrations', 0))"))
                connection.commit()
