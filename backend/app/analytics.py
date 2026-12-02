"""Aggregate in SQL; load bounded details, never every span payload in a time window."""
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal
import math
from sqlalchemy import case, func, select
from .database import Span, Trace, now
from .services import span_json, trace_json


def overview(db, project_id, environment='', days=7):
    query = select(Trace).where(Trace.project_id == project_id, Trace.started >= now() - timedelta(days=days))
    if environment:
        query = query.where(Trace.environment == environment)
    else:
        query = query.where(Trace.environment != 'recorded-replay')
    traces = query.cte('selected_traces')
    spans = select(Span).where(Span.trace_id.in_(select(traces.c.id))).cte('selected_spans')
    metrics = select(
        func.count().label('span_count'),
        func.coalesce(func.sum(spans.c.input_tokens + spans.c.output_tokens), 0).label('tokens'),
        func.coalesce(func.sum(spans.c.cost), 0).label('known_cost'),
        func.coalesce(func.sum(case((spans.c.cost.is_(None), 1), else_=0)), 0).label('unpriced_spans'),
        func.coalesce(func.sum(case((spans.c.kind == 'llm', 1), else_=0)), 0).label('llm_calls'),
        func.coalesce(func.sum(case((spans.c.kind == 'tool', 1), else_=0)), 0).label('tool_calls'))
    aggregate = dict(db.execute(metrics).mappings().one())
    trace_metrics = db.execute(select(func.count(), func.sum(case((traces.c.status == 'success', 1), else_=0)), func.sum(case((traces.c.status == 'error', 1), else_=0)), func.count(func.distinct(traces.c.agent))).select_from(traces)).one()
    duration_by_trace = select(spans.c.trace_id, func.coalesce(func.max(case((spans.c.parent_id.is_(None), spans.c.duration_ms))), func.max(spans.c.duration_ms), 0).label('duration')).group_by(spans.c.trace_id).cte('durations')
    durations = sorted(db.scalars(select(func.coalesce(duration_by_trace.c.duration, 0)).select_from(traces).outerjoin(duration_by_trace, duration_by_trace.c.trace_id == traces.c.id)))
    def percentile(p):
        return durations[max(0, math.ceil(len(durations) * p) - 1)] if durations else 0
    daily_counts = db.execute(select(func.date(traces.c.started), func.count(), func.sum(case((traces.c.status == 'error', 1), else_=0))).group_by(func.date(traces.c.started))).all()
    daily_usage = {str(day): (tokens, cost) for day, tokens, cost in db.execute(select(func.date(traces.c.started), func.sum(spans.c.input_tokens + spans.c.output_tokens), func.sum(spans.c.cost)).select_from(traces).join(spans, spans.c.trace_id == traces.c.id).group_by(func.date(traces.c.started)))}
    series = [{'date': str(day), 'executions': count, 'errors': errors or 0, 'tokens': daily_usage.get(str(day), (0, 0))[0] or 0, 'known_cost': str(daily_usage.get(str(day), (0, 0))[1] or Decimal(0))} for day, count, errors in daily_counts]
    model = spans.c.data['model'].as_string()
    models = [{'name': name, 'calls': count, 'tokens': tokens} for name, count, tokens in db.execute(select(model, func.count(), func.sum(spans.c.input_tokens + spans.c.output_tokens)).where(model.is_not(None)).group_by(model))]
    recent = list(db.scalars(query.where(Trace.status == 'error').order_by(Trace.started.desc()).limit(10)))
    error_spans = list(db.scalars(select(Span).where(Span.trace_id.in_([t.id for t in recent])))) if recent else []
    grouped = defaultdict(list)
    for span in error_spans:
        grouped[span.trace_id].append(span)
    slowest = list(db.scalars(select(Span).where(Span.trace_id.in_(select(traces.c.id))).order_by(Span.duration_ms.desc()).limit(10)))
    return {**aggregate, 'known_cost': str(aggregate['known_cost']), 'executions': trace_metrics[0], 'success': trace_metrics[1] or 0, 'errors': trace_metrics[2] or 0,
            'active_agents': trace_metrics[3], 'average_latency': sum(durations) / len(durations) if durations else 0, 'p50': percentile(.5), 'p95': percentile(.95), 'p99': percentile(.99),
            'series': sorted(series, key=lambda row: row['date']), 'models': models, 'slowest_spans': [span_json(s) for s in slowest], 'recent_errors': [trace_json(t, grouped[t.id]) for t in recent]}
