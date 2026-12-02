from test_workflows import batch, ingest


def test_allowlisted_live_replay(client, workspace):
    _, key = workspace
    ingest(client, key, batch())
    result = client.post('/v1/traces/trace-a/replay', json={'mode': 'live', 'adapter': 'local-research', 'input': 'distributed systems'})
    assert result.status_code == 200
    trace = client.get('/v1/traces/' + result.json()['trace_id']).json()
    assert trace['agent'] == 'local-research'
    assert trace['status'] == 'success'
    assert len(trace['spans']) == 5
    failed = client.post('/v1/traces/trace-a/replay', json={'mode': 'live', 'adapter': 'local-support', 'input': 'fail refund'})
    assert client.get('/v1/traces/' + failed.json()['trace_id']).json()['status'] == 'error'
    assert client.post('/v1/traces/trace-a/replay', json={'mode': 'live', 'adapter': 'shell-command', 'input': 'unsafe'}).status_code == 422
