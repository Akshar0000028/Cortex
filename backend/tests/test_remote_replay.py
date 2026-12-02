import json
import socket
from datetime import datetime, UTC
import pytest
from app.remote_replay import execute, registry
from app.replay import execute as local_execute
from test_workflows import batch, ingest


def configure(monkeypatch, side_effecting=False):
    monkeypatch.setenv('REPLAY_ALLOWED_HOSTS', 'agents.example.com')
    monkeypatch.setenv('REPLAY_ADAPTERS_JSON', json.dumps([{'name': 'remote-support', 'url': 'https://agents.example.com/run', 'side_effecting': side_effecting, 'auth_env': 'TEST_AGENT_TOKEN'}]))
    monkeypatch.setenv('TEST_AGENT_TOKEN', 'not-a-real-provider-credential')


def test_remote_adapter_contract_and_dns_pinning(monkeypatch):
    configure(monkeypatch)
    called = []
    trace = {'id': 'original', 'agent': 'agent', 'started': datetime.now(UTC).isoformat(), 'spans': [{'id': 'root', 'name': 'agent', 'kind': 'agent', 'started': datetime.now(UTC).isoformat(), 'duration_ms': 1}]}
    class Connection:
        def __init__(self, hostname, address):
            assert (hostname, address) == ('agents.example.com', '8.8.8.8')
        def request(self, method, path, body, headers):
            called.append(headers)
        def getresponse(self):
            class Response:
                status = 200
                def read(self, limit):
                    return json.dumps({'trace': trace}).encode()
            return Response()
        def close(self):
            pass
    result = execute(registry()['remote-support'], 'hello', 'old-trace', 'request-123', {}, Connection, lambda *a, **kw: [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('8.8.8.8', 443))])
    assert result['id'] != 'original'
    assert result['spans'][0]['id'] != 'root'
    assert result['agent'] == 'remote-support'
    assert called[0]['Idempotency-Key'] == 'request-123'
    assert called[0]['Authorization'].startswith('Bearer ')
    assert 'TEST_AGENT_TOKEN' not in str(result)


def test_side_effect_authorization_and_idempotency(client, workspace, monkeypatch):
    _, key = workspace
    ingest(client, key, batch())
    configure(monkeypatch, True)
    body = {'mode': 'live', 'adapter': 'remote-support', 'request_id': 'request-123', 'input': 'hello'}
    assert client.post('/v1/traces/trace-a/replay', json=body).status_code == 403
    calls = []
    def run(*args):
        calls.append('called')
        return local_execute('local-research', 'hello')
    monkeypatch.setattr('app.remote_replay.execute', run)
    body['authorize_side_effects'] = True
    first = client.post('/v1/traces/trace-a/replay', json=body)
    assert first.status_code == 200
    second = client.post('/v1/traces/trace-a/replay', json=body)
    assert second.json()['trace_id'] == first.json()['trace_id']
    assert calls == ['called']
    assert client.post('/v1/traces/trace-a/replay', json={**body, 'input': 'different'}).status_code == 409


def test_remote_failure_is_not_automatically_repeated(client, workspace, monkeypatch):
    _, key = workspace
    ingest(client, key, batch())
    configure(monkeypatch)
    def fail(*args):
        raise TimeoutError('private credential details')
    monkeypatch.setattr('app.remote_replay.execute', fail)
    body = {'mode': 'live', 'adapter': 'remote-support', 'request_id': 'request-123'}
    first = client.post('/v1/traces/trace-a/replay', json=body)
    assert first.status_code == 502
    assert 'private credential' not in first.text
    assert client.post('/v1/traces/trace-a/replay', json=body).status_code == 409


def test_remote_config_requires_explicit_allowlist(monkeypatch):
    configure(monkeypatch)
    monkeypatch.setenv('REPLAY_ALLOWED_HOSTS', '')
    with pytest.raises(ValueError, match='allowlisted'):
        registry()
