"""Exercise the actual production Compose stack through its HTTPS entrypoint."""
import os
import subprocess
import time
from uuid import uuid4
import httpx
from cortex import Cortex

compose = ['docker', 'compose', '--env-file', os.getenv('COMPOSE_ENV_FILE', '.runtime/ci.env'), '-f', 'docker-compose.production.yml']
base = os.getenv('E2E_BASE_URL', 'https://localhost')
insecure = os.getenv('E2E_ALLOW_SELF_SIGNED') == '1'
with httpx.Client(base_url=base + '/api', verify=not insecure, headers={'Origin': base}, timeout=15) as client:
    deadline = time.monotonic() + 60
    while True:
        try:
            result = client.get('/ready')
            if result.is_success:
                break
        except httpx.HTTPError:
            pass
        if time.monotonic() > deadline:
            raise SystemExit('Production HTTPS stack did not become ready')
        time.sleep(1)
    response = client.post('/v1/auth/register', json={'email': f'container-{uuid4()}@example.com', 'password': 'ephemeral-container-passphrase'})
    response.raise_for_status()
    assert 'secure' in response.headers['set-cookie'].lower()
    assert 'httponly' in response.headers['set-cookie'].lower()
    project = client.post('/v1/projects', json={'name': 'Production integration'}).json()
    key = client.post('/v1/api-keys', json={'project_id': project['id'], 'name': 'smoke'}).json()
    sdk = Cortex(key['secret'], endpoint=base + '/api', transport=httpx.HTTPTransport(verify=not insecure))
    @sdk.trace(name='container-agent')
    def agent():
        with sdk.context('retrieve', 'retriever') as span:
            span['output'] = ['a local document']
        return 'a local document'
    agent()
    assert sdk.flush()
    assert sdk.dropped == 0
    sdk.close()
    traces = client.get('/v1/traces', params={'project_id': project['id']}).json()
    trace_id = traces['items'][0]['id']
    assert traces['items'][0]['span_count'] == 2
    assert client.get('/v1/analytics/overview', params={'project_id': project['id']}).json()['executions'] == 1
    dataset = client.post('/v1/datasets', json={'project_id': project['id'], 'name': 'Durability check', 'items': [{'trace_id': trace_id, 'reference': 'local document'}]}).json()
    subprocess.run(compose + ['stop', 'worker'], check=True)
    try:
        response = client.post('/v1/datasets/' + dataset['id'] + '/evaluate', json={})
        assert response.status_code == 202
        run_id = response.json()['id']
        subprocess.run(compose + ['restart', 'api'], check=True)
        time.sleep(3)
    finally:
        subprocess.run(compose + ['up', '-d', 'worker'], check=True)
    deadline = time.monotonic() + 60
    while True:
        response = client.get('/v1/evaluation-runs', params={'project_id': project['id']})
        if response.is_success:
            runs = response.json()
            if any(r['id'] == run_id and r['status'] == 'completed' for r in runs):
                break
        if time.monotonic() > deadline:
            raise SystemExit('Durable evaluation did not complete after restart')
        time.sleep(1)
    assert client.delete('/v1/api-keys/' + key['id']).is_success
    print('HTTPS, secure cookies, PostgreSQL migrations, Python SDK, SQL analytics and durable restart recovery passed.')
