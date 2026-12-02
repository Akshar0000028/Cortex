from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254, pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
    password: str = Field(min_length=10, max_length=128)


class Name(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class SpanIn(BaseModel):
    id: str = Field(min_length=1, max_length=128)
    parent_id: str | None = Field(default=None, max_length=128)
    name: str = Field(min_length=1, max_length=200)
    kind: Literal['agent', 'llm', 'tool', 'retriever', 'embedding', 'chain', 'guardrail', 'evaluation', 'custom'] = 'custom'
    started: datetime
    duration_ms: int = Field(ge=0, le=604800000)
    status: Literal['running', 'success', 'error'] = 'success'
    input_tokens: int = Field(default=0, ge=0, le=100_000_000)
    output_tokens: int = Field(default=0, ge=0, le=100_000_000)
    cached_tokens: int = Field(default=0, ge=0, le=100_000_000)
    model: str | None = None
    provider: str | None = None
    input: object = None
    output: object = None
    error: str | None = None
    attributes: dict = Field(default_factory=dict)

    @model_validator(mode='after')
    def valid(self):
        if self.started.tzinfo is None:
            raise ValueError('started must include timezone')
        if self.parent_id == self.id or self.cached_tokens > self.input_tokens:
            raise ValueError('invalid parent or cached token count')
        return self


class TraceIn(BaseModel):
    id: str = Field(min_length=1, max_length=128)
    agent: str = Field(min_length=1, max_length=200)
    environment: str = Field(default='development', max_length=100)
    session_id: str | None = None
    started: datetime
    status: Literal['running', 'success', 'error'] = 'success'
    tags: list[str] = Field(default_factory=list, max_length=50)
    input: object = None
    output: object = None
    spans: list[SpanIn] = Field(max_length=1000)

    @model_validator(mode='after')
    def valid(self):
        if self.started.tzinfo is None:
            raise ValueError('started must include timezone')
        return self


class Batch(BaseModel):
    traces: list[TraceIn] = Field(min_length=1, max_length=100)
