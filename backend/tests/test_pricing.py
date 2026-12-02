from decimal import Decimal
from app.schemas import SpanIn
from app.pricing import calculate


def test_historical_decimal_pricing(monkeypatch):
    monkeypatch.setenv('MODEL_PRICING_JSON', '[{"model":"example","effective_from":"2025-01-01T00:00:00+00:00","input":"2","output":"8","cached":"1"},{"model":"example","effective_from":"2027-01-01T00:00:00+00:00","input":"4","output":"16"}]')
    span = SpanIn(id='s', name='generate', kind='llm', model='example', started='2026-01-01T00:00:00+00:00', duration_ms=1, input_tokens=1000, cached_tokens=200, output_tokens=500)
    assert calculate(span) == Decimal('.005800000')
    assert calculate(span.model_copy(update={'model': 'unknown'})) is None
