"""Own local servers, execute browser workflows and benchmark, then tear down."""
import json
import os
from pathlib import Path
import platform
import runpy
import subprocess
import sys
import tempfile
import time
from uuid import uuid4

import httpx

root = Path(__file__).resolve().parents[1]
web = root / 'frontend'
env = {**os.environ, 'HOSTNAME': '127.0.0.1', 'PORT': '3000'}
processes = []
with tempfile.TemporaryFile(mode='w+') as api_log, tempfile.TemporaryFile(mode='w+') as web_log:
    try:
        if os.getenv('REUSE_BACKEND') != '1':
            processes.append(subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', '8000'], cwd=root / 'backend', env=env, stdout=api_log, stderr=api_log, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0))
        processes.append(subprocess.Popen(['node', 'server.mjs'], cwd=web, env=env, stdout=web_log, stderr=web_log, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0))
        with httpx.Client(timeout=2) as client:
            for target in ('http://127.0.0.1:8000/ready', 'http://localhost:3000'):
                deadline = time.monotonic() + 30
                while True:
                    try:
                        if client.get(target).is_success:
                            break
                    except httpx.HTTPError:
                        pass
                    if time.monotonic() > deadline:
                        raise RuntimeError('Server did not become ready: ' + target)
                    time.sleep(.2)
        print('API readiness and web HTTP checks passed', flush=True)
        subprocess.run(['npm.cmd' if os.name == 'nt' else 'npm', 'run', 'test:e2e'], cwd=web, env=env, check=True)
        if os.getenv('SKIP_BENCHMARK') == '1':
            print('Browser verification complete; benchmark deliberately not repeated')
            sys.exit(0)
        with httpx.Client(base_url='http://127.0.0.1:8000') as client:
            client.post('/v1/auth/register', json={'email': f'benchmark-{uuid4()}@example.com', 'password': 'local-benchmark-passphrase'}).raise_for_status()
            p = client.post('/v1/projects', json={'name': 'Isolated benchmark'}).json()
            key = client.post('/v1/api-keys', json={'project_id': p['id'], 'name': 'benchmark'}).json()
            os.environ['CORTEX_API_KEY'] = key['secret']
            try:
                print('Sequential local SQLite benchmark after batch optimization:', flush=True)
                runpy.run_path(str(root / 'scripts/benchmark.py'), run_name='__main__')
            finally:
                client.delete('/v1/api-keys/' + key['id'])
        print(json.dumps({'platform': platform.platform(), 'verification': 'complete'}))
    except Exception:
        for name, log in [('api', api_log), ('web', web_log)]:
            log.seek(0)
            print(name + ' log tail:', log.read()[-3000:])
        raise
    finally:
        for process in processes:
            process.terminate()
        for process in processes:
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
