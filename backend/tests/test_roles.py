def test_viewer_and_organization_membership(client, workspace):
    pid, _ = workspace
    client.post('/v1/auth/logout', json={})
    client.post('/v1/auth/register', json={'email': 'viewer@example.com', 'password': 'viewer-passphrase'})
    client.post('/v1/auth/logout', json={})
    client.post('/v1/auth/login', json={'email': 'engineer@example.com', 'password': 'test-passphrase-123'})
    org = client.post('/v1/organizations', json={'name': 'Engineering'}).json()
    assert client.get('/v1/organizations').json()[0]['name'] == 'Engineering'
    assert client.post(f'/v1/projects/{pid}/organization', json={'organization_id': org['id']}).status_code == 200
    assert client.post(f'/v1/projects/{pid}/members', json={'email': 'viewer@example.com', 'role': 'viewer'}).status_code == 200
    client.post('/v1/auth/logout', json={})
    client.post('/v1/auth/login', json={'email': 'viewer@example.com', 'password': 'viewer-passphrase'})
    assert client.get(f'/v1/traces?project_id={pid}').status_code == 200
    assert client.post(f'/v1/projects/{pid}/demo', json={}).status_code == 403
    assert client.post('/v1/api-keys', json={'project_id': pid, 'name': 'denied'}).status_code == 403
    assert client.post(f'/v1/projects/{pid}/members', json={'email': 'viewer@example.com', 'role': 'admin'}).status_code == 403
    assert client.get('/v1/organizations').json() == []
