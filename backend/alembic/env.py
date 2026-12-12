from alembic import context
from sqlalchemy import create_engine, pool
from app.config import Settings
from app.models import Base
url = Settings().database_url
def run_migrations_offline():
    context.configure(url=url,target_metadata=Base.metadata,literal_binds=True,dialect_opts={'paramstyle':'named'})
    with context.begin_transaction(): context.run_migrations()
def run_migrations_online():
    engine=create_engine(url,poolclass=pool.NullPool)
    with engine.connect() as conn:
        context.configure(connection=conn,target_metadata=Base.metadata,compare_type=True)
        with context.begin_transaction(): context.run_migrations()
    engine.dispose()
if context.is_offline_mode(): run_migrations_offline()
else: run_migrations_online()
