from datetime import datetime, timedelta, UTC
from sqlalchemy import Float, case, cast, func, select
from .analytics import overview
from .database import Record, Span, Trace, now
from .jobs import enqueue
from .locking import lock


def evaluate_rule(db, rule):
    lock(db, 'alert:' + rule.id)
    db.refresh(rule)
    cutoff = now() - timedelta(days=rule.data['window_days'])
    name = rule.data['metric']
    if name == 'evaluation_score':
        value = db.scalar(select(func.avg(cast(Record.data['score'].as_string(), Float))).where(Record.project_id == rule.project_id, Record.kind == 'evaluation', Record.created >= cutoff))
    elif name == 'tool_failure_rate':
        value = db.scalar(select(func.avg(case((Span.status == 'error', 1.0), else_=0.0))).join(Trace, Trace.id == Span.trace_id).where(Span.project_id == rule.project_id, Span.kind == 'tool', Trace.started >= cutoff, Trace.environment != 'recorded-replay'))
    else:
        metrics = overview(db, rule.project_id, days=rule.data['window_days'])
        value = metrics['errors'] / metrics['executions'] if name == 'error_rate' and metrics['executions'] else 0 if name == 'error_rate' else float(metrics[name])
    previous = rule.data.get('last_triggered')
    cooldown = bool(previous and datetime.fromisoformat(previous).replace(tzinfo=UTC) > now() - timedelta(minutes=rule.data['cooldown_minutes']))
    exceeded = value is not None and (value < rule.data['threshold'] if rule.data.get('direction', 'above') == 'below' else value > rule.data['threshold'])
    triggered = bool(exceeded and not cooldown)
    if triggered:
        event = Record(project_id=rule.project_id, kind='alert_event', data={'alert_id': rule.id, 'name': rule.data['name'], 'severity': rule.data.get('severity', 'warning'), 'value': value, 'status': 'open'})
        db.add(event)
        db.flush()
        rule.data = {**rule.data, 'last_triggered': now().isoformat()}
        if rule.data.get('webhook_url'):
            enqueue(db, rule.project_id, 'webhook', {'url': rule.data['webhook_url'], 'event_id': event.id, 'event': {'id': event.id, **event.data}})
    return {'triggered': triggered, 'value': value, 'cooldown': cooldown}
