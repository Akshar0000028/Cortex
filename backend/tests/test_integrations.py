from types import SimpleNamespace as Object
from cortex.integrations import openai_chat, langgraph_invoke
from test_sdk import sdk


def test_openai_visible_content_and_usage():
    c, captured = sdk()
    response = Object(model='example', usage=Object(prompt_tokens=100, completion_tokens=20, prompt_tokens_details=Object(cached_tokens=10)), choices=[Object(message=Object(content='visible', reasoning_content='must not capture'))])
    client = Object(chat=Object(completions=Object(create=lambda **kw: response)))
    assert openai_chat(c, client, model='example', messages=[{'role': 'user', 'content': 'hello'}]) is response
    c.flush()
    c.close()
    span = captured[0]['spans'][0]
    assert span['input_tokens'] == 100
    assert span['cached_tokens'] == 10
    assert span['output'] == ['visible']
    assert 'must not capture' not in str(captured)


def test_langgraph_invocation_contract():
    c, captured = sdk()
    graph = Object(invoke=lambda value, **kw: {'answer': value['query']})
    assert langgraph_invoke(c, graph, {'query': 'hello'}) == {'answer': 'hello'}
    c.flush()
    c.close()
    assert captured[0]['agent'] == 'langgraph.invoke'
