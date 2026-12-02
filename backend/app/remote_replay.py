"""Explicit operator-configured HTTP agent adapters; never execute arbitrary local code."""
import json
import os
from urllib.parse import urlsplit
from pydantic import BaseModel, Field, TypeAdapter
from .database import uid
from .schemas import TraceIn
from .webhooks import endpoint, PinnedHTTPS, deadline


class Adapter(BaseModel):
    name: str = Field(pattern=r'^remote-[a-z0-9-]{1,60}$')
    url: str
    side_effecting: bool
    auth_env: str | None = Field(default=None, pattern=r'^[A-Z][A-Z0-9_]*$')


def registry():
    adapters = TypeAdapter(list[Adapter]).validate_python(json.loads(os.getenv('REPLAY_ADAPTERS_JSON', '[]')))
    allowed = {h.strip().lower() for h in os.getenv('REPLAY_ALLOWED_HOSTS', '').split(',') if h.strip()}
    seen = set()
    for adapter in adapters:
        parts = urlsplit(adapter.url)
        if parts.scheme != 'https' or not parts.hostname or parts.hostname.lower() not in allowed or parts.username or parts.password or parts.fragment or parts.port not in (443, None):
            raise ValueError('Replay adapters require operator-allowlisted public HTTPS endpoints')
        if adapter.name in seen:
            raise ValueError('Duplicate replay adapter name')
        if adapter.auth_env and not os.getenv(adapter.auth_env):
            raise ValueError('Configured replay authentication environment variable is missing')
        seen.add(adapter.name)
    return {adapter.name: adapter for adapter in adapters}


def execute(adapter, input, original_id, request_id, configuration, connection_class=PinnedHTTPS, resolver=None):
    kwargs = {'allowed_env': 'REPLAY_ALLOWED_HOSTS'}
    if resolver is not None:
        kwargs['resolver'] = resolver
    parts, address = endpoint(adapter.url, **kwargs)
    payload = json.dumps({'input': input, 'original_trace_id': original_id, 'request_id': request_id, 'configuration': configuration}, separators=(',', ':')).encode()
    if len(payload) > 100000:
        raise ValueError('Replay request is too large')
    headers = {'Content-Type': 'application/json', 'Idempotency-Key': request_id}
    if adapter.auth_env:
        headers['Authorization'] = 'Bearer ' + os.environ[adapter.auth_env]
    connection = connection_class(parts.hostname, address)
    try:
        with deadline(connection):
            connection.request('POST', (parts.path or '/') + ('?' + parts.query if parts.query else ''), body=payload, headers=headers)
            response = connection.getresponse()
            body = response.read(1_000_001)
            if response.status != 200 or len(body) > 1_000_000:
                raise ValueError('Adapter must return a bounded successful trace; redirects are forbidden')
            trace = TraceIn.model_validate(json.loads(body)['trace'])
    finally:
        connection.close()
    mapping = {span.id: uid() for span in trace.spans}
    if len(mapping) != len(trace.spans):
        raise ValueError('Duplicate adapter span IDs')
    for span in trace.spans:
        if span.parent_id and span.parent_id not in mapping:
            raise ValueError('Adapter trace must include every parent')
    data = trace.model_dump(mode='json')
    data.update(id=uid(), agent=adapter.name, environment='replay', tags=['live-remote-replay', 'original:' + original_id])
    for span in data['spans']:
        original_parent = span['parent_id']
        span['id'] = mapping[span['id']]
        span['parent_id'] = mapping.get(original_parent)
    return data
