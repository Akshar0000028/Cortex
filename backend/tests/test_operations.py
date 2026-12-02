from datetime import timedelta
import sys
import pytest
from sqlalchemy import select
from app.database import RateBucket, Record, Trace, WorkerState, now
from app.maintenance import scheduled, retain
from app import worker, manage


def test_scheduler_cooldown_and_retention(client, workspace):
    pid, _ = workspace
    assert client.post(f'/v1/projects/{pid}/demo', json={}).is_success
    rule = client.post('/v1/alerts', json={'project_id': pid, 'name': 'Error budget', 'metric': 'error_rate', 'threshold': 0}).json()
    with client.factory() as db:
        scheduled(db)
        scheduled(db)
        events = list(db.scalars(select(Record).where(Record.kind == 'alert_event')))
        assert len(events) == 1
        assert events[0].data['alert_id'] == rule['id']
        db.add(RateBucket(id='expired', count=1, expires=now() - timedelta(days=1)))
        before = len(list(db.scalars(select(Trace))))
        removed = retain(db, 1)
        db.commit()
        assert 0 < removed < before
        assert db.get(RateBucket, 'expired') is None
        assert db.get(Record, rule['id']) is not None
    event_id = client.get(f'/v1/alert-events?project_id={pid}').json()[0]['id']
    assert client.post(f'/v1/alert-events/{event_id}/resolve', json={}).json()['status'] == 'resolved'


def test_worker_healthcheck_reports_stale_heartbeat(client, workspace, monkeypatch):
    monkeypatch.setattr(worker, 'SessionLocal', client.factory)
    monkeypatch.setattr(sys, 'argv', ['worker', '--healthcheck'])
    with pytest.raises(SystemExit) as failed:
        worker.main()
    assert failed.value.code == 1
    with client.factory() as db:
        db.add(WorkerState(id='worker', updated=now()))
        db.commit()
    with pytest.raises(SystemExit) as healthy:
        worker.main()
    assert healthy.value.code == 0


def test_interactive_account_bootstrap_and_password_reset(client, workspace, monkeypatch):
    monkeypatch.setattr(manage, 'SessionLocal', client.factory)
    monkeypatch.setattr(manage.getpass, 'getpass', lambda _: 'new-secret-passphrase')
    monkeypatch.setattr(sys, 'argv', ['manage', 'create-user', '--email', 'operator@example.com'])
    manage.main()
    assert client.post('/v1/auth/login', json={'email': 'operator@example.com', 'password': 'new-secret-passphrase'}).is_success
    monkeypatch.setattr(manage.getpass, 'getpass', lambda _: 'replacement-passphrase')
    monkeypatch.setattr(sys, 'argv', ['manage', 'reset-password', '--email', 'operator@example.com'])
    manage.main()
    assert client.get('/v1/auth/me').status_code == 401
    assert client.post('/v1/auth/login', json={'email': 'operator@example.com', 'password': 'replacement-passphrase'}).is_success
