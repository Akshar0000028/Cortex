import atexit
import contextvars
import functools
import inspect
import queue
import random
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime

import httpx

_trace = contextvars.ContextVar('cortex_trace', default=None)
_parent = contextvars.ContextVar('cortex_parent', default=None)


def _redact(value):
    import re
    if isinstance(value, dict):
        return {str(k): '[REDACTED]' if re.search(r'password|secret|api.?key|authorization|access.?token', str(k), re.IGNORECASE) else _redact(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_redact(v) for v in value]
    if isinstance(value, str):
        return re.sub(r'(?i)(?:Bearer\s+\S+|(?:sk-|ctx_)[A-Za-z0-9_-]{8,})', '[REDACTED]', value)[:50000]
    if value is None or isinstance(value, (int, float, bool)):
        return value
    return _redact(repr(value))


class Cortex:
    def __init__(self, api_key, project='', endpoint='http://localhost:8000', environment='development', buffer_size=1000, batch_size=20, sampling=1.0, capture=True, transport=None):
        if not 0 <= sampling <= 1 or buffer_size < 1 or batch_size < 1:
            raise ValueError('Invalid sampling or buffer configuration')
        self.api_key, self.project, self.endpoint = api_key, project, endpoint.rstrip('/')
        self.environment, self.sampling, self.capture = environment, sampling, capture
        self.batch_size = batch_size
        self.queue = queue.Queue(maxsize=buffer_size)
        self.client = httpx.Client(timeout=5, transport=transport)
        self.dropped = 0
        self._stop = threading.Event()
        self._worker = threading.Thread(target=self._export, daemon=True)
        self._worker.start()
        atexit.register(self.close)

    def _export(self):
        while not self._stop.is_set() or not self.queue.empty():
            try:
                batch = [self.queue.get(timeout=.1)]
            except queue.Empty:
                continue
            while len(batch) < self.batch_size:
                try:
                    batch.append(self.queue.get_nowait())
                except queue.Empty:
                    break
            delivered = False
            for attempt in range(3):
                try:
                    response = self.client.post(self.endpoint + '/v1/ingest', headers={'Authorization': 'Bearer ' + self.api_key}, json={'traces': batch})
                    response.raise_for_status()
                    delivered = True
                    break
                except Exception:
                    time.sleep(.05 * 2**attempt)
            if not delivered:
                self.dropped += len(batch)
            for _ in batch:
                self.queue.task_done()

    def flush(self, timeout=10):
        deadline = time.monotonic() + timeout
        while self.queue.unfinished_tasks and time.monotonic() < deadline:
            time.sleep(.01)
        return self.queue.unfinished_tasks == 0

    def close(self):
        if self._stop.is_set():
            return
        self.flush()
        self._stop.set()
        self._worker.join(timeout=16)
        if not self._worker.is_alive():
            self.client.close()

    def trace(self, name=None):
        return self._decorate(name, 'agent', True)

    def span(self, name=None, kind='custom'):
        return self._decorate(name, kind, False)

    def _decorate(self, name, kind, root):
        def decorator(fn):
            if inspect.iscoroutinefunction(fn):
                @functools.wraps(fn)
                async def async_wrapped(*args, **kwargs):
                    with self.context(name or fn.__name__, kind, root, {'args': args, 'kwargs': kwargs}) as span:
                        result = await fn(*args, **kwargs)
                        if self.capture:
                            span['output'] = _redact(result)
                        return result
                return async_wrapped

            @functools.wraps(fn)
            def wrapped(*args, **kwargs):
                with self.context(name or fn.__name__, kind, root, {'args': args, 'kwargs': kwargs}) as span:
                    result = fn(*args, **kwargs)
                    if self.capture:
                        span['output'] = _redact(result)
                    return result
            return wrapped
        return decorator

    @contextmanager
    def context(self, name, kind='custom', root=False, input=None):
        trace = _trace.get()
        owned = root or trace is None
        token = None
        sampled = random.random() < self.sampling if owned else trace['_sampled']
        if owned:
            trace = {'id': str(uuid.uuid4()), 'agent': name, 'environment': self.environment, 'started': datetime.now(UTC).isoformat(), 'status': 'success', 'spans': [], '_sampled': sampled}
            token = _trace.set(trace)
        span = {'id': str(uuid.uuid4()), 'parent_id': None if owned else _parent.get(), 'name': name, 'kind': kind,
                'started': datetime.now(UTC).isoformat(), 'status': 'success', 'attributes': {}, 'input_tokens': 0, 'output_tokens': 0}
        if self.capture:
            span['input'] = _redact(input)
        parent_token = _parent.set(span['id'])
        started = time.monotonic()
        try:
            yield span
        except BaseException as exc:
            span['status'] = trace['status'] = 'error'
            span['error'] = _redact(f'{type(exc).__name__}: {exc}')
            raise
        finally:
            span['duration_ms'] = max(0, int((time.monotonic() - started) * 1000))
            if not self.capture:
                span.pop('input', None)
                span.pop('output', None)
            trace['spans'].append(_redact(span))
            _parent.reset(parent_token)
            if owned:
                trace['input'] = span.get('input')
                trace['output'] = span.get('output')
                _trace.reset(token)
                if sampled:
                    try:
                        self.queue.put_nowait({k: v for k, v in trace.items() if k != '_sampled'})
                    except queue.Full:
                        self.dropped += 1


__all__ = ['Cortex']
