"""OTLP/HTTP JSON trace mapping (protobuf encoding is intentionally unsupported)."""
import json
import re
from datetime import datetime, timezone


def value(item):
    for key in ('stringValue', 'intValue', 'doubleValue', 'boolValue'):
        if key in item:
            return item[key]
    return None


def convert(payload):
    traces = {}
    for resource in payload.get('resourceSpans', []):
        attrs = {a['key']: value(a['value']) for a in resource.get('resource', {}).get('attributes', [])}
        for scope in resource.get('scopeSpans', []):
            for s in scope.get('spans', []):
                tid, sid = s['traceId'], s['spanId']
                if not re.fullmatch('[0-9a-fA-F]{32}', tid) or not re.fullmatch('[0-9a-fA-F]{16}', sid) or int(tid, 16) == 0 or int(sid, 16) == 0:
                    raise ValueError('Invalid OTLP hex trace/span ID')
                attributes = {a['key']: value(a['value']) for a in s.get('attributes', [])}
                begin, end = int(s['startTimeUnixNano']), int(s['endTimeUnixNano'])
                if end < begin:
                    raise ValueError('Span ends before it starts')
                started = datetime.fromtimestamp(begin / 1e9, timezone.utc).isoformat()
                trace = traces.setdefault(tid, {'id': tid, 'agent': attrs.get('service.name', 'otel-agent'), 'environment': attrs.get('deployment.environment.name', 'development'), 'started': started, 'status': 'success', 'spans': []})
                trace['started'] = min(trace['started'], started)
                status = 'error' if s.get('status', {}).get('code') == 2 else 'success'
                if status == 'error':
                    trace['status'] = 'error'
                operation = attributes.get('gen_ai.operation.name')
                kind = attributes.get('cortex.kind') or ('llm' if operation in ('chat', 'text_completion', 'generate_content') else 'embedding' if operation == 'embeddings' else 'custom')
                parent = s.get('parentSpanId') or None
                if parent and int(parent, 16) == 0:
                    parent = None
                span = {'id': sid, 'parent_id': parent, 'name': s['name'], 'kind': kind, 'started': started, 'duration_ms': (end - begin) // 1_000_000,
                        'status': status, 'model': attributes.get('gen_ai.response.model', attributes.get('gen_ai.request.model')),
                        'provider': attributes.get('gen_ai.provider.name'), 'input_tokens': int(attributes.get('gen_ai.usage.input_tokens', 0)),
                        'output_tokens': int(attributes.get('gen_ai.usage.output_tokens', 0)), 'error': s.get('status', {}).get('message') if status == 'error' else None,
                        'attributes': {k: v for k, v in attributes.items() if k.startswith(('cortex.', 'gen_ai.request.')) and not re.search('reasoning|chain.of.thought', k, re.I)}}
                for field in ('input', 'output'):
                    raw = attributes.get('cortex.' + field)
                    if raw is not None:
                        try:
                            span[field] = json.loads(raw)
                        except (ValueError, TypeError):
                            span[field] = raw
                trace['spans'].append(span)
    return {'traces': list(traces.values())}
