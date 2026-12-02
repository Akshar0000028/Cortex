"""Operator-supplied pricing history; decimal USD per million tokens."""
import json
import os
from datetime import datetime, timezone
from decimal import Decimal
from functools import lru_cache
from pydantic import BaseModel, Field, TypeAdapter, field_validator


class Rate(BaseModel):
    model: str = Field(min_length=1)
    provider: str | None = None
    effective_from: datetime
    input: Decimal = Field(ge=0)
    output: Decimal = Field(ge=0)
    cached: Decimal | None = Field(default=None, ge=0)

    @field_validator('effective_from')
    @classmethod
    def timezone_required(cls, value):
        if value.tzinfo is None:
            raise ValueError('Pricing effective dates must include timezone')
        return value.astimezone(timezone.utc)


@lru_cache(maxsize=4)
def rates(raw):
    return TypeAdapter(list[Rate]).validate_python(json.loads(raw))


def calculate(span):
    if span.kind not in ('llm', 'embedding') or span.model == 'cortex-local-v1':
        return Decimal('0')
    configured = rates(os.getenv('MODEL_PRICING_JSON', '[]'))
    applicable = [r for r in configured if r.model == span.model and (r.provider is None or r.provider == span.provider) and r.effective_from <= span.started]
    if not applicable:
        return None
    rate = max(applicable, key=lambda r: (r.effective_from, r.provider is not None))
    return ((Decimal(span.input_tokens - span.cached_tokens) * rate.input + Decimal(span.cached_tokens) * (rate.cached if rate.cached is not None else rate.input) + Decimal(span.output_tokens) * rate.output) / Decimal(1_000_000)).quantize(Decimal('.000000001'))
