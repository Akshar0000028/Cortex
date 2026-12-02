def test_otlp_json_receiver(client, workspace):
    _, key = workspace
    payload = {'resourceSpans': [{'resource': {'attributes': [{'key': 'service.name', 'value': {'stringValue': 'otel-agent'}}]}, 'scopeSpans': [{'spans': [{'traceId': 'a' * 32, 'spanId': 'b' * 16, 'name': 'operation', 'startTimeUnixNano': '1767225600000000000', 'endTimeUnixNano': '1767225600100000000', 'status': {'code': 2, 'message': 'tool failed'}, 'attributes': []}]}]}]}
    assert client.post('/v1/otlp/v1/traces', json=payload).status_code == 401
    response = client.post('/v1/otlp/v1/traces', json=payload, headers={'Authorization': 'Bearer ' + key['secret']})
    assert response.status_code == 200
    trace = client.get('/v1/traces/' + 'a' * 32).json()
    assert trace['agent'] == 'otel-agent'
    assert trace['spans'][0]['duration_ms'] == 100
    assert trace['status'] == 'error'
