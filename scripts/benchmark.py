"""Small reproducible HTTP benchmark. Never prints the API key."""
import argparse
import json
import os
import platform
import statistics
import time
import uuid
from datetime import datetime, timezone
import httpx

parser = argparse.ArgumentParser()
parser.add_argument('--endpoint', default='http://127.0.0.1:8000')
parser.add_argument('--batches', type=int, default=20)
parser.add_argument('--spans', type=int, default=50)
args = parser.parse_args()
key = os.environ['CORTEX_API_KEY']
latencies = []
with httpx.Client(timeout=30) as client:
    overall = time.perf_counter()
    for _ in range(args.batches):
        stamp = datetime.now(timezone.utc).isoformat()
        trace = {'id': str(uuid.uuid4()), 'agent': 'benchmark-agent', 'environment': 'benchmark', 'started': stamp,
                 'spans': [{'id': str(uuid.uuid4()), 'name': 'benchmark', 'started': stamp, 'duration_ms': 1} for _ in range(args.spans)]}
        started = time.perf_counter()
        response = client.post(args.endpoint + '/v1/ingest', headers={'Authorization': 'Bearer ' + key}, json={'traces': [trace]})
        response.raise_for_status()
        latencies.append((time.perf_counter() - started) * 1000)
    elapsed = time.perf_counter() - overall
print(json.dumps({'platform': platform.platform(), 'python': platform.python_version(), 'logical_cpus': os.cpu_count(),
                  'batches': args.batches, 'spans': args.batches * args.spans, 'elapsed_s': elapsed,
                  'spans_per_second': args.batches * args.spans / elapsed,
                  'request_p50_ms': statistics.median(latencies),
                  'request_p95_ms': sorted(latencies)[max(0, __import__('math').ceil(.95 * len(latencies)) - 1)],
                  'limitations': 'Sequential local HTTP ingestion only; no million-span dataset or production concurrency.'}, indent=2))
