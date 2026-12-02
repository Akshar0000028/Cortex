"""PostgreSQL-backed, leased jobs. No process-local background-task queue."""
from datetime import timedelta
from uuid import NAMESPACE_URL, uuid5
from sqlalchemy import and_, or_, select, update
from .database import Job, Record, SessionLocal, now, uid


def enqueue(db, project_id, kind, payload):
    job = Job(project_id=project_id, kind=kind, payload=payload)
    db.add(job)
    return job


def claim(factory=SessionLocal):
    stamp = now()
    with factory() as db:
        eligible = or_(and_(Job.status.in_(['queued', 'retry']), Job.available_at <= stamp), and_(Job.status == 'running', Job.locked_until < stamp))
        job = db.scalar(select(Job).where(eligible).order_by(Job.available_at, Job.id).with_for_update(skip_locked=True).limit(1))
        if not job:
            return None
        token = uid()
        result = db.execute(update(Job).where(Job.id == job.id, eligible).values(status='running', attempts=Job.attempts + 1, lease=token, locked_until=stamp + timedelta(minutes=5)).execution_options(synchronize_session=False))
        if not result.rowcount:
            db.rollback()
            return None
        job_id = job.id
        db.commit()
        return job_id, token


def evaluation(db, job):
    run = db.get(Record, job.payload['run_id'])
    if not run or run.project_id != job.project_id:
        raise ValueError('Evaluation run no longer exists')
    scores = []
    for index, (trace_id, output, reference) in enumerate(job.payload['items']):
        expected = set(reference.casefold().split())
        if not expected:
            raise ValueError('Empty reference')
        score = len(expected & set(output.casefold().split())) / len(expected)
        scores.append(score)
        record_id = str(uuid5(NAMESPACE_URL, f'cortex-evaluation:{run.id}:{index}'))
        if not db.get(Record, record_id):
            db.add(Record(id=record_id, project_id=job.project_id, kind='evaluation', data={'trace_id': trace_id, 'run_id': run.id, 'score': score, 'reference': reference, 'evaluator': 'reference-token-overlap', 'version': '1', 'judgment': 'heuristic, not verified correctness', 'cost': '0'}))
    run.data = {**run.data, 'status': 'completed', 'average_score': sum(scores) / len(scores) if scores else None}


def process_one(factory=SessionLocal, handlers=None):
    claimed = claim(factory)
    if not claimed:
        return False
    job_id, token = claimed
    try:
        with factory() as db:
            job = db.scalar(select(Job).where(Job.id == job_id).with_for_update())
            if job.lease != token:
                return True
            if handlers is None:
                from .webhooks import deliver
                handlers = {'evaluation': evaluation, 'webhook': deliver}
            handlers[job.kind](db, job)
            job.status, job.locked_until, job.lease, job.last_error = 'completed', None, None, None
            # Completed jobs no longer need captured payloads.
            job.payload = {'run_id': job.payload['run_id']} if 'run_id' in job.payload else {}
            db.commit()
    except Exception as exc:
        with factory() as db:
            job = db.get(Job, job_id)
            if job.lease != token:
                return True
            job.status = 'failed' if job.attempts >= 5 else 'retry'
            # Error messages can contain credentials/URLs; persist type only.
            job.last_error = type(exc).__name__
            job.available_at = now() + timedelta(seconds=min(300, 2 ** job.attempts))
            job.locked_until, job.lease = None, None
            if job.status == 'failed' and job.kind == 'evaluation':
                run = db.get(Record, job.payload.get('run_id'))
                if run:
                    run.data = {**run.data, 'status': 'failed', 'error': job.last_error}
            db.commit()
    return True
