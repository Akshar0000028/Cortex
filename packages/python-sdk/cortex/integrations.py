"""Explicit adapters; only application-visible text and usage are captured."""


def openai_chat(cortex, client, **kwargs):
    """Instrument one non-streaming OpenAI chat.completions.create call."""
    if kwargs.get('stream'):
        raise ValueError('Streaming adapter is not supported')
    with cortex.context('openai.chat', 'llm', input=kwargs.get('messages')) as span:
        response = client.chat.completions.create(**kwargs)
        span['provider'] = 'openai'
        span['model'] = response.model
        if response.usage:
            span['input_tokens'] = response.usage.prompt_tokens
            span['output_tokens'] = response.usage.completion_tokens
            details = getattr(response.usage, 'prompt_tokens_details', None)
            span['cached_tokens'] = getattr(details, 'cached_tokens', 0) or 0
        if cortex.capture:
            span['output'] = [choice.message.content for choice in response.choices]
        return response


def langgraph_invoke(cortex, graph, input, **kwargs):
    """Trace a compiled LangGraph invocation; nested nodes need explicit spans."""
    @cortex.trace(name='langgraph.invoke')
    def invoke():
        return graph.invoke(input, **kwargs)
    return invoke()


async def langgraph_ainvoke(cortex, graph, input, **kwargs):
    @cortex.trace(name='langgraph.ainvoke')
    async def invoke():
        return await graph.ainvoke(input, **kwargs)
    return await invoke()
