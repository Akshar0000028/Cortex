"""Reproducible stored demo telemetry, explicitly labeled synthetic."""
from datetime import timedelta

from .database import now, uid
from .schemas import Batch


def demo_batch():
    traces = []
    for i in range(48):
        trace_id, root, retrieve, generate = uid(), uid(), uid(), uid()
        started = now() - timedelta(hours=i * 3)
        failure = i % 7 == 0
        duration = 640 + (i * 173 % 3500)
        query = ['Explain distributed systems', 'How do I trace an agent?', 'Check refund eligibility'][i % 3]
        spans = [
            {'id': root, 'name': ['research-agent', 'rag-agent', 'support-agent'][i % 3], 'kind': 'agent', 'started': started.isoformat(), 'duration_ms': duration, 'status': 'error' if failure else 'success', 'input': query, 'output': None if failure else 'Cortex captures application-visible traces and nested spans.'},
            {'id': retrieve, 'parent_id': root, 'name': 'knowledge.search', 'kind': 'retriever', 'started': (started + timedelta(milliseconds=30)).isoformat(), 'duration_ms': 180 + i * 3, 'output': ['Cortex captures application-visible traces and nested spans.']},
            {'id': uid(), 'parent_id': root, 'name': 'policy.check', 'kind': 'guardrail', 'started': (started + timedelta(milliseconds=30)).isoformat(), 'duration_ms': 95, 'output': {'allowed': True}},
            {'id': generate, 'parent_id': root, 'name': 'response.generate', 'kind': 'llm', 'model': 'cortex-local-v1', 'started': (started + timedelta(milliseconds=250)).isoformat(), 'duration_ms': duration - 300, 'input_tokens': 320 + i * 17, 'output_tokens': 80 + i * 3, 'input': {'messages': [{'role': 'user', 'content': query}]}, 'output': 'Cortex captures application-visible traces and nested spans.'},
            {'id': uid(), 'parent_id': root, 'name': 'support.lookup' if failure else 'response.validate', 'kind': 'tool' if failure else 'evaluation', 'started': (started + timedelta(milliseconds=duration - 50)).isoformat(), 'duration_ms': 50, 'status': 'error' if failure else 'success', 'error': 'TimeoutError: simulated downstream tool timeout' if failure else None, 'output': None if failure else {'valid': True}},
        ]
        traces.append({'id': trace_id, 'agent': spans[0]['name'], 'environment': 'demo', 'session_id': f'demo-session-{i // 4}', 'started': started.isoformat(), 'status': spans[0]['status'], 'input': query, 'output': spans[0]['output'], 'tags': ['synthetic', 'reproducible-demo'], 'spans': spans})
    return Batch.model_validate({'traces': traces})
