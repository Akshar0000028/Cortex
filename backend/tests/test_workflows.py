from datetime import datetime, timezone
from app.security import redact


def batch(trace='trace-a', spans=None, model='cortex-local-v1'):
    return {'traces': [{'id': trace, 'agent': 'research', 'started': datetime.now(timezone.utc).isoformat(), 'status': 'error', 'output': 'distributed systems use messages', 'spans': spans if spans is not None else [
        {'id': trace + '-root', 'name': 'research', 'kind': 'agent', 'started': datetime.now(timezone.utc).isoformat(), 'duration_ms': 1000, 'status': 'error'},
        {'id': trace + '-llm', 'parent_id': trace + '-root', 'name': 'generate', 'kind': 'llm', 'model': model, 'started': datetime.now(timezone.utc).isoformat(), 'duration_ms': 800, 'input_tokens': 100, 'output_tokens': 50},
        {'id': trace + '-tool', 'parent_id': trace + '-root', 'name': 'lookup', 'kind': 'tool', 'started': datetime.now(timezone.utc).isoformat(), 'duration_ms': 100, 'status': 'error', 'error': 'TimeoutError: simulated', 'input': {'api_key': 'secret'}}]}]}


def ingest(client, key, body):
    return client.post('/v1/ingest', headers={'Authorization': 'Bearer ' + key['secret']}, json=body)


def test_authentication(client):
    assert client.get('/v1/projects').status_code == 401
    creds = {'email': 'test@example.com', 'password': 'long-password'}
    assert client.post('/v1/auth/register', json=creds).status_code == 201
    assert client.post('/v1/auth/register', json=creds).status_code == 409
    assert client.post('/v1/auth/logout', json={}).status_code == 200
    assert client.get('/v1/auth/me').status_code == 401
    assert client.post('/v1/auth/login', json={**creds, 'password': 'wrong-password'}).status_code == 401
    assert client.post('/v1/auth/login', json=creds).status_code == 200


def test_ingestion_idempotency_and_analytics(client, workspace):
    pid, key = workspace
    body = batch()
    assert ingest(client, key, body).json()['accepted_spans'] == 3
    assert ingest(client, key, body).json()['accepted_spans'] == 0
    detail = client.get('/v1/traces/trace-a').json()
    assert detail['tokens'] == 150
    assert detail['cost'] == '0E-9'
    assert detail['spans'][2]['input']['api_key'] == '[REDACTED]'
    metrics = client.get(f'/v1/analytics/overview?project_id={pid}').json()
    assert metrics['executions'] == 1
    assert metrics['p95'] == 1000
    assert metrics['errors'] == 1
    assert client.get(f'/v1/traces?project_id={pid}&limit=0').status_code == 422


def test_unknown_prices(client, workspace):
    pid, key = workspace
    assert ingest(client, key, batch(model='unknown-model')).status_code == 200
    assert client.get('/v1/traces/trace-a').json()['cost'] is None
    assert client.get(f'/v1/analytics/cost?project_id={pid}').json()['unpriced_spans'] == 1


def test_tenant_isolation_and_key_revocation(client, workspace):
    pid, key = workspace
    ingest(client, key, batch())
    client.post('/v1/auth/logout', json={})
    client.post('/v1/auth/register', json={'email': 'outsider@example.com', 'password': 'different-password'})
    assert client.get(f'/v1/traces?project_id={pid}').status_code == 403
    assert client.get('/v1/traces/trace-a').status_code == 403
    assert client.post('/v1/api-keys', json={'project_id': pid, 'name': 'attack'}).status_code == 403
    other = client.post('/v1/projects', json={'name': 'other'}).json()['id']
    other_key = client.post('/v1/api-keys', json={'project_id': other, 'name': 'other'}).json()
    assert ingest(client, other_key, batch()).status_code == 409
    assert client.delete('/v1/api-keys/' + other_key['id']).status_code == 200
    assert ingest(client, other_key, batch('new')).status_code == 401


def test_out_of_order_and_cycle(client, workspace):
    _, key = workspace
    stamp = datetime.now(timezone.utc).isoformat()
    child = {'id': 'child', 'parent_id': 'parent', 'name': 'tool', 'started': stamp, 'duration_ms': 1}
    parent = {'id': 'parent', 'name': 'agent', 'started': stamp, 'duration_ms': 2}
    assert ingest(client, key, batch(spans=[child])).status_code == 200
    assert ingest(client, key, batch('another', spans=[parent])).status_code == 409
    assert ingest(client, key, batch(spans=[parent])).status_code == 200
    cycle = [{'id': 'x', 'parent_id': 'y', 'name': 'x', 'started': stamp, 'duration_ms': 1}, {'id': 'y', 'parent_id': 'x', 'name': 'y', 'started': stamp, 'duration_ms': 1}]
    assert ingest(client, key, batch('cycle', spans=cycle)).status_code == 422


def test_debug_diff_evaluation_replay(client, workspace):
    pid, key = workspace
    ingest(client, key, batch())
    ingest(client, key, batch('trace-b'))
    diagnosis = client.post('/v1/traces/trace-a/diagnose', json={}).json()
    assert any(f['span_ids'] == ['trace-a-tool'] for f in diagnosis['findings'])
    diff = client.post('/v1/traces/compare', json={'left': 'trace-a', 'right': 'trace-b'}).json()
    assert len(diff['spans']) == 3
    assert not any(s['change'] in ('added', 'removed') for s in diff['spans'])
    result = client.post('/v1/evaluations', json={'trace_id': 'trace-a', 'reference': 'distributed systems'}).json()
    assert result['score'] == 1
    assert len(client.get(f'/v1/evaluations?project_id={pid}').json()) == 1
    assert client.post('/v1/traces/trace-a/replay', json={'mode': 'live'}).status_code == 422
    replay = client.post('/v1/traces/trace-a/replay', json={'mode': 'recorded'}).json()
    assert replay['trace_id'] != 'trace-a'
    assert client.get('/v1/traces/' + replay['trace_id']).json()['span_count'] == 3
    assert client.get('/v1/traces/' + replay['trace_id']).json()['environment'] == 'recorded-replay'
    assert client.get(f'/v1/analytics/overview?project_id={pid}').json()['executions'] == 2


def test_dataset_alerts_and_demo(client, workspace):
    pid, _ = workspace
    assert client.post(f'/v1/projects/{pid}/demo', json={}).json()['accepted_spans'] == 240
    assert client.post(f'/v1/projects/{pid}/demo', json={}).status_code == 409
    ds = client.post('/v1/datasets', json={'project_id': pid, 'name': 'reference', 'items': [{'reference': 'hello'}]})
    assert ds.json()['version'] == 1
    rule = client.post('/v1/alerts', json={'project_id': pid, 'name': 'Errors', 'metric': 'error_rate', 'threshold': 0}).json()
    assert client.post(f"/v1/alerts/{rule['id']}/check", json={}).json()['triggered'] is True
    assert client.post(f"/v1/alerts/{rule['id']}/check", json={}).json()['cooldown'] is True
    event = client.get(f'/v1/alert-events?project_id={pid}').json()[0]
    assert client.post(f"/v1/alert-events/{event['id']}/acknowledge", json={}).json()['status'] == 'acknowledged'


def test_payload_boundaries(client, workspace):
    _, key = workspace
    assert client.post('/v1/ingest', content='x' * 2_000_001).status_code == 413
    assert client.post('/v1/projects', json={'name': 'bad'}, headers={'Origin': 'https://attacker.invalid'}).status_code == 403
    invalid = batch()
    invalid['traces'][0]['spans'][0]['started'] = '2026-01-01T00:00:00'
    assert ingest(client, key, invalid).status_code == 422


def test_redaction():
    assert redact({'nested': [{'Authorization': 'secret'}], 'text': 'Bearer abcdef'}) == {'nested': [{'Authorization': '[REDACTED]'}], 'text': '[REDACTED]'}
