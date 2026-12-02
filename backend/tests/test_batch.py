from test_workflows import batch, ingest


def test_batch_cross_trace_parents_rejected_atomically(client, workspace):
    pid, key = workspace
    a, b = batch('a'), batch('b')
    a['traces'][0]['spans'][0]['parent_id'] = 'b-root'
    result = ingest(client, key, {'traces': a['traces'] + b['traces']})
    assert result.status_code == 409
    assert client.get(f'/v1/traces?project_id={pid}').json()['total'] == 0


def test_non_utc_timestamp_normalizes(client, workspace):
    _, key = workspace
    data = batch()
    data['traces'][0]['started'] = '2026-01-01T05:30:00+05:30'
    data['traces'][0]['spans'][0]['started'] = '2026-01-01T05:30:00+05:30'
    assert ingest(client, key, data).status_code == 200
    trace = client.get('/v1/traces/trace-a').json()
    assert trace['started'] == '2026-01-01T00:00:00+00:00'
    assert next(s for s in trace['spans'] if s['id'] == 'trace-a-root')['started'] == '2026-01-01T00:00:00+00:00'
