# SDK

Install `python -m pip install -e packages/python-sdk`. Import `Cortex` from `cortex`. Export credentials through environment variables; do not commit them.

`@cortex.trace(name=...)` creates a root trace; `@cortex.span(name=...,kind=...)` creates a nested span. Both handle sync and async functions. `with cortex.context(name,kind,input=...) as span` supports manual instrumentation, attributes, token counts and models:

```python
with cortex.context('generate', 'llm') as span:
    span['model'] = 'your-model'
    span['input_tokens'] = 100
    span['output_tokens'] = 50
    span['attributes']['temperature'] = 0
```

Contextvars isolate async tasks and preserve parent relationships. The root must await spawned tasks before returning; detached tasks are not tracked after the root exports. Generator/streaming decorators are not supported. Exceptions propagate normally and are recorded; exporter failures are retried three times without raising into the agent.

Queue capacity, export batch size, sampling probability, environment and capture behavior are configurable. `flush(timeout=10)` returns whether queued work finished, not whether every export succeeded. Inspect `dropped` for overflow and export failures. `close()` flushes and stops the daemon. Buffers are memory-only; process crashes can lose queued traces.

Secret field redaction is recursive and string patterns mask common bearer/provider key forms. This is a baseline, not a complete DLP system. Use `capture=False` for sensitive workloads and sanitize custom attributes yourself. The SDK never captures private chain-of-thought.

The secondary TypeScript SDK exports explicit `Trace` batches with timeout and failure isolation. It does not implement automatic async context propagation or provider instrumentation.

`cortex.integrations.openai_chat(cortex, client, model=..., messages=...)` instruments a non-streaming OpenAI chat completion and records visible content, model, reported input/output and cached tokens. It deliberately omits reasoning fields. `langgraph_invoke(cortex, graph, input)` and `langgraph_ainvoke(...)` wrap compiled graph invocation; individual nodes require explicit spans. Adapters have local contract tests; live provider-account verification has not been performed. Anthropic and streaming adapters are pending.

The API accepts OTLP/HTTP JSON at `/v1/otlp/v1/traces`, with a project Bearer key. Set an OpenTelemetry exporter's encoding to JSON or convert protobuf upstream. The receiver supports resourceSpans/scopeSpans, hex trace/span IDs, nanosecond start/end times, status and common gen_ai model/token attributes. Arbitrary attributes are not automatically retained; explicit cortex.input/output fields may capture visible payloads. Protobuf, OTLP metrics/logs, array-valued attributes, links and events are unsupported.
