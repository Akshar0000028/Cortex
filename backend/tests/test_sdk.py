import asyncio
import json
import httpx
import pytest
from cortex import Cortex


def sdk():
    captured = []
    def handler(request):
        captured.extend(json.loads(request.content)['traces'])
        return httpx.Response(200, json={'accepted_spans': 1})
    return Cortex('ctx_test', transport=httpx.MockTransport(handler)), captured


def test_nested_exception_and_redaction():
    c, captured = sdk()
    @c.span(name='tool', kind='tool')
    def tool(password):
        raise ValueError('simulated failure')
    @c.trace(name='agent')
    def agent():
        tool(password='never-capture')
    with pytest.raises(ValueError):
        agent()
    assert c.flush()
    c.close()
    trace = captured[0]
    assert trace['status'] == 'error'
    child, root = trace['spans']
    assert child['parent_id'] == root['id']
    assert child['input']['kwargs']['password'] == '[REDACTED]'


def test_async_concurrency():
    c, captured = sdk()
    @c.span(name='parallel', kind='tool')
    async def tool(i):
        await asyncio.sleep(.001)
        return i
    @c.trace(name='async-agent')
    async def agent(i):
        return await asyncio.gather(tool(i), tool(i + 1))
    async def run():
        await asyncio.gather(agent(0), agent(10))
    asyncio.run(run())
    assert c.flush()
    c.close()
    assert len(captured) == 2
    for trace in captured:
        root = next(s for s in trace['spans'] if s['parent_id'] is None)
        assert all(s['parent_id'] == root['id'] for s in trace['spans'] if s != root)


def test_exporter_failure_and_sampling():
    c = Cortex('key', transport=httpx.MockTransport(lambda _: httpx.Response(503)))
    @c.trace(name='safe')
    def safe():
        return 42
    assert safe() == 42
    assert c.flush()
    assert c.dropped == 1
    c.close()
    other, captured = sdk()
    other.sampling = 0
    other.trace(name='excluded')(lambda: 1)()
    other.flush()
    other.close()
    assert not captured
