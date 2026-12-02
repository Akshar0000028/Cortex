from datetime import timedelta
import socket
import pytest
from sqlalchemy import select
from app.config import validate_config
from app.database import Job, Record, now
from app.jobs import process_one
from app.webhooks import endpoint, send


def test_production_configuration_fails_closed(monkeypatch):
    monkeypatch.setenv('APP_ENV', 'production')
    monkeypatch.setenv('DATABASE_URL', 'sqlite:///not-production.db')
    with pytest.raises(RuntimeError, match='PostgreSQL'):
        validate_config()
    monkeypatch.setenv('DATABASE_URL', 'postgresql+psycopg://example/cortex')
    monkeypatch.setenv('COOKIE_SECURE', 'false')
    with pytest.raises(RuntimeError, match='COOKIE_SECURE'):
        validate_config()
    monkeypatch.setenv('COOKIE_SECURE', 'true')
    monkeypatch.setenv('CORS_ORIGINS', 'http://example.com')
    with pytest.raises(RuntimeError, match='HTTPS'):
        validate_config()
    monkeypatch.setenv('CORS_ORIGINS', 'https://cortex.example.com')
    monkeypatch.setenv('AUTO_CREATE_SCHEMA', 'false')
    validate_config()


def test_disabled_signup_and_no_validation_secret_echo(client, monkeypatch):
    monkeypatch.setenv('ALLOW_SIGNUPS', 'false')
    assert client.post('/v1/auth/register', json={'email': 'test@example.com', 'password': 'valid-passphrase'}).status_code == 403
    response = client.post('/v1/auth/login', json={'email': 'invalid', 'password': 'mysecret'})
    assert response.status_code == 422
    assert 'mysecret' not in response.text
    assert all('input' not in item for item in response.json()['detail'])


def test_empty_evaluation_reference(client, workspace):
    assert client.post('/v1/evaluations', json={'trace_id': 'unused', 'reference': '   '}).status_code == 422


def test_worker_reclaims_expired_lease_and_is_atomic(client, workspace):
    pid, _ = workspace
    with client.factory() as db:
        job = Job(project_id=pid, kind='test', status='running', payload={}, attempts=1, lease='dead-worker', locked_until=now() - timedelta(seconds=1))
        db.add(job)
        db.commit()
        job_id = job.id
    def fails(db, job):
        db.add(Record(project_id=pid, kind='test_result', data={}))
        db.flush()
        raise RuntimeError('do not persist secret details')
    assert process_one(client.factory, {'test': fails})
    with client.factory() as db:
        job = db.get(Job, job_id)
        assert job.status == 'retry'
        assert job.last_error == 'RuntimeError'
        assert not list(db.scalars(select(Record).where(Record.kind == 'test_result')))
        job.available_at = now() - timedelta(seconds=1)
        db.commit()
    calls = []
    assert process_one(client.factory, {'test': lambda *_: calls.append('executed')})
    assert not process_one(client.factory, {'test': lambda *_: calls.append('duplicate')})
    assert calls == ['executed']


def resolved(address):
    return lambda *args, **kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 6, '', (address, 443))]


@pytest.mark.parametrize('url', ['http://hooks.example.com', 'https://user:pass@hooks.example.com', 'https://hooks.example.com:8443', 'https://unlisted.example.com', 'https://hooks.example.com/#fragment'])
def test_webhook_url_policy(monkeypatch, url):
    monkeypatch.setenv('WEBHOOK_ALLOWED_HOSTS', 'hooks.example.com')
    with pytest.raises(ValueError):
        endpoint(url, resolved('8.8.8.8'))


@pytest.mark.parametrize('address', ['127.0.0.1', '10.0.0.1', '169.254.169.254', '::1', '192.168.1.1'])
def test_webhook_rejects_private_dns(monkeypatch, address):
    monkeypatch.setenv('WEBHOOK_ALLOWED_HOSTS', 'hooks.example.com')
    with pytest.raises(ValueError, match='public'):
        endpoint('https://hooks.example.com', resolved(address))


def test_webhook_pins_dns_signs_payload_and_refuses_redirect(monkeypatch):
    monkeypatch.setenv('WEBHOOK_ALLOWED_HOSTS', 'hooks.example.com')
    monkeypatch.setenv('WEBHOOK_SIGNING_SECRET', 'x' * 32)
    captured = []
    class Connection:
        def __init__(self, host, address):
            assert (host, address) == ('hooks.example.com', '8.8.8.8')
        def request(self, method, path, body, headers):
            captured.append((method, path, body, headers))
        def getresponse(self):
            class Response:
                status = 302
                def read(self, limit):
                    return b''
            return Response()
        def close(self):
            pass
    with pytest.raises(RuntimeError, match='redirects'):
        send('https://hooks.example.com/events?a=1', {'test': True}, 'event-id', resolved('8.8.8.8'), Connection)
    assert captured[0][1] == '/events?a=1'
    assert captured[0][3]['X-Cortex-Signature'].startswith('sha256=')


def test_http_deadline_interrupts_a_connection_even_without_idle_timeout():
    from threading import Event
    from app.webhooks import deadline
    closed = Event()
    shutdown = Event()
    class Socket:
        def shutdown(self, how):
            shutdown.set()
    class Connection:
        _deadline_socket = Socket()
        sock = None  # HTTPConnection can detach this while a response body is active.
        def close(self):
            closed.set()
    with deadline(Connection(), seconds=.01):
        assert closed.wait(timeout=1)
    assert shutdown.is_set()
