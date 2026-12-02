from test_workflows import batch, ingest


def test_versioned_batch_evaluation(client, workspace):
    pid, key = workspace
    ingest(client, key, batch())
    dataset = client.post('/v1/datasets', json={'project_id': pid, 'name': 'References', 'items': [{'trace_id': 'trace-a', 'reference': 'distributed systems'}]}).json()
    version = client.post(f"/v1/datasets/{dataset['id']}/versions", json={'items': [{'trace_id': 'trace-a', 'reference': 'unrelated'}]}).json()
    assert version['version'] == 2
    assert len(client.get(f"/v1/datasets/{dataset['id']}/versions").json()) == 2
    response = client.post(f"/v1/datasets/{dataset['id']}/evaluate", json={})
    assert response.status_code == 202
    from app.jobs import process_one
    assert process_one(client.factory)
    runs = client.get(f'/v1/evaluation-runs?project_id={pid}').json()
    assert runs[0]['status'] == 'completed'
    assert runs[0]['average_score'] == 1
