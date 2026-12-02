from collections import Counter
from datetime import timezone

from .security import redact


def price(span):
    from .pricing import calculate
    return calculate(span)


def span_json(s):
    return {**s.data, 'id': s.id, 'parent_id': s.parent_id, 'name': s.name, 'kind': s.kind,
            'started': s.started.replace(tzinfo=timezone.utc).isoformat(), 'duration_ms': s.duration_ms, 'status': s.status,
            'input_tokens': s.input_tokens, 'output_tokens': s.output_tokens,
            'cost': str(s.cost) if s.cost is not None else None}


def trace_json(t, spans):
    costs = [s.cost for s in spans]
    return {**t.data, 'id': t.id, 'agent': t.agent, 'environment': t.environment,
            'session_id': t.session_id, 'started': t.started.replace(tzinfo=timezone.utc).isoformat(), 'status': t.status,
            'duration_ms': max((s.duration_ms for s in spans if not s.parent_id), default=max((s.duration_ms for s in spans), default=0)),
            'tokens': sum(s.input_tokens + s.output_tokens for s in spans),
            'cost': str(sum(costs)) if all(c is not None for c in costs) else None,
            'span_count': len(spans)}


def diagnose(spans):
    findings = []
    counts = Counter((s.kind, s.name) for s in spans)
    for s in spans:
        reason = None
        remediation = ''
        if s.status == 'error':
            reason, remediation = 'Execution failure', 'Inspect the recorded exception and validate tool inputs; retry only safe operations.'
        elif s.duration_ms > 5000:
            reason, remediation = 'Slow span', 'Check downstream latency and configure a timeout.'
        elif s.kind == 'retriever' and s.data.get('output') in ([], None, ''):
            reason, remediation = 'Missing retrieval results', 'Check document coverage and retrieval filters.'
        elif s.input_tokens + s.output_tokens > 16000:
            reason, remediation = 'High token consumption', 'Reduce context or bound generated output.'
        elif counts[(s.kind, s.name)] > 4:
            reason, remediation = 'Possible repeated loop', 'Inspect retry limits and agent termination conditions.'
        if reason:
            findings.append({'summary': reason, 'span_ids': [s.id], 'severity': 'error' if s.status == 'error' else 'warning',
                             'confidence': 'deterministic observation; cause requires investigation',
                             'evidence': redact(s.data.get('error') or f'{s.name}: {s.duration_ms}ms, {s.input_tokens + s.output_tokens} tokens'),
                             'remediation': remediation})
    return {'engine': 'cortex-rules-v1', 'summary': f'{len(findings)} evidence-linked observations', 'findings': findings}


def align(spans):
    by_id = {s.id: s for s in spans}
    result = {}
    ordinals = Counter()
    def path(s, visited):
        if s.id in visited:
            return 'cycle'
        prefix = path(by_id[s.parent_id], visited | {s.id}) if s.parent_id in by_id else ''
        return f'{prefix}/{s.kind}:{s.name}'
    for s in sorted(spans, key=lambda x: (x.started, x.id)):
        p = path(s, set())
        ordinals[p] += 1
        result[f'{p}#{ordinals[p]}'] = span_json(s)
    return result


def compare(left, right):
    a, b = align(left), align(right)
    fields = ['input', 'output', 'model', 'duration_ms', 'input_tokens', 'output_tokens', 'cost', 'status', 'error', 'attributes']
    return [{'path': p, 'change': 'added' if p not in a else 'removed' if p not in b else 'modified' if any(a[p].get(f) != b[p].get(f) for f in fields) else 'unchanged',
             'left': a.get(p), 'right': b.get(p)} for p in sorted(a.keys() | b.keys())]
