"""Allowlisted, deterministic replay adapters. No network, filesystem or external tools."""
import time
from .database import now, uid

DOCUMENTS = [
    'Distributed systems coordinate independent computers using messages.',
    'Cortex captures application-visible traces and nested spans.',
    'Refunds require a valid order identifier.',
]


def execute(adapter, query, environment='replay'):
    if adapter not in ('local-research', 'local-rag', 'local-support'):
        raise ValueError('Unsupported adapter')
    root = uid()
    spans = []
    started = now()
    tick = time.perf_counter()
    def step(name, kind, function, input):
        stamp = now()
        start = time.perf_counter()
        s = {'id': uid(), 'parent_id': root, 'name': name, 'kind': kind, 'started': stamp.isoformat(), 'input': input, 'status': 'success'}
        try:
            result = function()
            s['output'] = result
            return result
        except Exception as exc:
            s['status'], s['error'] = 'error', f'{type(exc).__name__}: {exc}'
            raise
        finally:
            s['duration_ms'] = int((time.perf_counter() - start) * 1000)
            spans.append(s)
    output, status = None, 'success'
    try:
        if adapter == 'local-research':
            step('plan', 'chain', lambda: ['retrieve', 'compose', 'validate'], query)
        words = set(query.casefold().split())
        docs = step('knowledge.search', 'retriever', lambda: sorted(DOCUMENTS, key=lambda d: -len(words & set(d.casefold().split())))[:2], query)
        if adapter == 'local-support':
            def support_tool():
                if 'fail' in words:
                    raise TimeoutError('Simulated local support timeout')
                return {'order': 'local-demo-order', 'eligible': True}
            step('support.lookup', 'tool', support_tool, {'query': query})
        output = step('local.compose', 'custom', lambda: ' '.join(docs), docs)
        step('response.validate', 'guardrail', lambda: {'nonempty': bool(output)}, output)
    except Exception:
        status = 'error'
    spans.insert(0, {'id': root, 'name': adapter, 'kind': 'agent', 'started': started.isoformat(), 'duration_ms': int((time.perf_counter() - tick) * 1000), 'status': status, 'input': query, 'output': output})
    return {'id': uid(), 'agent': adapter, 'environment': environment, 'started': started.isoformat(), 'status': status, 'input': query, 'output': output, 'tags': ['live-local-replay'], 'spans': spans}
