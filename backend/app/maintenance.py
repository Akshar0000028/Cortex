import os
from datetime import datetime, timedelta
from sqlalchemy import delete, select
from .database import Job, RateBucket, Record, Session, Span, Trace, now
from .locking import lock


def retain(db, days, batch_size=1000):
    if days < 1:
        raise ValueError('Retention days must be positive')
    lock(db, 'ingestion-relationships')
    ids = list(db.scalars(select(Trace.id).where(Trace.started < now() - timedelta(days=days)).limit(batch_size)))
    if ids:
        db.execute(delete(Span).where(Span.trace_id.in_(ids)))
        db.execute(delete(Trace).where(Trace.id.in_(ids)))
    cutoff = now() - timedelta(days=days)
    db.execute(delete(Job).where(Job.status.in_(['completed', 'failed']), Job.created < cutoff).execution_options(synchronize_session=False))
    db.execute(delete(Record).where(Record.created < cutoff, Record.kind.in_(['evaluation', 'evaluation_run', 'replay', 'audit', 'alert_event'])).execution_options(synchronize_session=False))
    db.execute(delete(Session).where(Session.expires < now()).execution_options(synchronize_session=False))
    db.execute(delete(RateBucket).where(RateBucket.expires < now()).execution_options(synchronize_session=False))
    return len(ids)


def scheduled(db):
    # A transaction lock makes periodic checks safe with multiple worker processes.
    lock(db, 'worker-scheduler')
    from .alerts import evaluate_rule
    for rule in db.scalars(select(Record).where(Record.kind == 'alert')):
        previous = rule.data.get('last_checked')
        if previous and datetime.fromisoformat(previous) > now() - timedelta(seconds=60):
            continue
        evaluate_rule(db, rule)
        rule.data = {**rule.data, 'last_checked': now().isoformat()}
    days = int(os.getenv('RETENTION_DAYS', '30'))
    retain(db, days)
    db.commit()
