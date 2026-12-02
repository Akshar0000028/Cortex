"""Actual PostgreSQL integration tests, enabled only with TEST_DATABASE_URL."""
import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.database import Base, Job, Project
from app.jobs import process_one
from app.main import store_batch
from app.schemas import Batch
from app.throttle import shared_allow
from test_workflows import batch


@pytest.fixture
def pg_factory():
    url = os.getenv('TEST_DATABASE_URL')
    if not url:
        pytest.skip('TEST_DATABASE_URL not configured; PostgreSQL tests run in CI')
    from sqlalchemy.engine import make_url
    if make_url(url).database != 'cortex_test':
        pytest.fail('Refusing integration fixtures outside dedicated cortex_test database')
    engine = create_engine(url, pool_pre_ping=True)
    schema = 'cortex_test_' + uuid4().hex
    with engine.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    isolated = engine.execution_options(schema_translate_map={None: schema})
    Base.metadata.create_all(isolated)
    try:
        yield sessionmaker(isolated, expire_on_commit=False)
    finally:
        with engine.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        engine.dispose()


def test_postgres_concurrent_duplicate_ingestion(pg_factory):
    with pg_factory() as db:
        p = Project(name='Concurrent test')
        db.add(p)
        db.commit()
        pid = p.id
    body = Batch.model_validate(batch())
    def write(_):
        with pg_factory() as db:
            accepted = store_batch(db, pid, body)
            db.commit()
            return accepted
    with ThreadPoolExecutor(max_workers=2) as executor:
        assert sorted(executor.map(write, range(2))) == [0, 3]


def test_postgres_workers_do_not_duplicate_jobs(pg_factory):
    with pg_factory() as db:
        p = Project(name='Worker test')
        db.add(p)
        db.flush()
        db.add_all([Job(project_id=p.id, kind='test', payload={}) for _ in range(12)])
        db.commit()
    calls = []
    def drain(_):
        while process_one(pg_factory, {'test': lambda db, job: calls.append(job.id)}):
            pass
    with ThreadPoolExecutor(max_workers=4) as executor:
        list(executor.map(drain, range(4)))
    assert len(calls) == len(set(calls)) == 12


def test_postgres_shared_rate_limit_is_atomic(pg_factory):
    with ThreadPoolExecutor(max_workers=8) as executor:
        allowed = list(executor.map(lambda _: shared_allow('same-client', 10, pg_factory), range(30)))
    assert sum(allowed) == 10
