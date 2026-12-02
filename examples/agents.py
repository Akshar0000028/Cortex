"""Deterministic local agents. No external model or paid account required."""
import argparse
import os
from cortex import Cortex

cortex = Cortex(api_key=os.environ.get('CORTEX_API_KEY', ''), endpoint=os.environ.get('CORTEX_ENDPOINT', 'http://localhost:8000'))
DOCUMENTS = ['Distributed systems coordinate independent computers using messages.', 'Cortex captures application-visible traces and nested spans.', 'Refunds require a valid order identifier.']


@cortex.span(name='knowledge.search', kind='retriever')
def retrieve(query):
    words = set(query.lower().split())
    return sorted(DOCUMENTS, key=lambda d: -len(words & set(d.lower().split())))[:2]


@cortex.span(name='local.generate', kind='llm')
def generate(documents):
    return ' '.join(documents)


@cortex.trace(name='research-agent')
def research(query):
    with cortex.context('plan', 'chain') as span:
        span['output'] = ['retrieve', 'summarize', 'validate']
    answer = generate(retrieve(query))
    with cortex.context('validate', 'guardrail') as span:
        span['output'] = {'nonempty': bool(answer)}
    return answer


@cortex.trace(name='rag-agent')
def rag(query):
    return generate(retrieve(query))


@cortex.trace(name='support-agent')
def support(query):
    docs = retrieve(query)
    with cortex.context('support.lookup', 'tool', input={'query': query}) as span:
        if 'fail' in query:
            raise TimeoutError('Simulated local support service timeout')
        span['output'] = {'order': 'demo-order', 'status': 'eligible'}
    return generate(docs)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--agent', choices=['research', 'rag', 'support'], default='research')
    parser.add_argument('--query', default='Explain distributed systems')
    args = parser.parse_args()
    try:
        print(globals()[args.agent](args.query))
    finally:
        print('Telemetry flushed:', cortex.flush(), 'dropped:', cortex.dropped)
        cortex.close()
