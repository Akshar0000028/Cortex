from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from .database import Record
from .security import redact


def routes(DB, CurrentUser, access, load_trace):
    router = APIRouter()

    class VersionRequest(BaseModel):
        items: list[dict] = Field(max_length=1000)

    def dataset(db, u, dataset_id):
        r = db.get(Record, dataset_id)
        if not r or r.kind != 'dataset':
            raise HTTPException(404, 'Dataset not found')
        access(db, u, r.project_id)
        return r

    @router.post('/v1/datasets/{dataset_id}/versions')
    def version(dataset_id: str, body: VersionRequest, db: DB, u: CurrentUser):
        r = dataset(db, u, dataset_id)
        access(db, u, r.project_id, True)
        versions = [v for v in db.scalars(select(Record).where(Record.project_id == r.project_id, Record.kind == 'dataset_version')) if v.data['dataset_id'] == dataset_id]
        number = max((v.data['version'] for v in versions), default=1) + 1
        v = Record(project_id=r.project_id, kind='dataset_version', data={'dataset_id': dataset_id, 'name': r.data['name'], 'version': number, 'items': redact(body.items)})
        db.add(v)
        db.commit()
        return {'id': v.id, **v.data}

    @router.get('/v1/datasets/{dataset_id}/versions')
    def versions(dataset_id: str, db: DB, u: CurrentUser):
        r = dataset(db, u, dataset_id)
        rows = [v for v in db.scalars(select(Record).where(Record.project_id == r.project_id, Record.kind == 'dataset_version')) if v.data['dataset_id'] == dataset_id]
        return [{'id': r.id, **r.data}] + [{'id': v.id, **v.data} for v in rows]

    class RunRequest(BaseModel):
        version_id: str | None = None

    @router.post('/v1/datasets/{dataset_id}/evaluate', status_code=202)
    def evaluate_dataset(dataset_id: str, body: RunRequest, tasks: BackgroundTasks, db: DB, u: CurrentUser):
        r = dataset(db, u, dataset_id)
        access(db, u, r.project_id, True)
        source = r
        if body.version_id and body.version_id != r.id:
            source = db.get(Record, body.version_id)
            if not source or source.project_id != r.project_id or source.kind != 'dataset_version' or source.data['dataset_id'] != r.id:
                raise HTTPException(404, 'Version not found')
        items = source.data['items']
        if len(items) > 100:
            raise HTTPException(422, 'Batch evaluation is limited to 100 items')
        # Validate every trace's project before scheduling any work.
        prepared = []
        for item in items:
            if not isinstance(item.get('trace_id'), str) or not isinstance(item.get('reference'), str) or not item['reference'].strip():
                raise HTTPException(422, 'Each item requires trace_id and a nonempty reference')
            trace, _ = load_trace(db, u, item['trace_id'])
            if trace.project_id != r.project_id:
                raise HTTPException(403, 'Dataset and trace projects must match')
            prepared.append((trace.id, str(trace.data.get('output', '')), item['reference']))
        run = Record(project_id=r.project_id, kind='evaluation_run', data={'dataset_id': r.id, 'version_id': source.id, 'status': 'queued', 'evaluator': 'reference-token-overlap', 'evaluator_version': '1', 'item_count': len(items), 'cost': '0'})
        db.add(run)
        db.commit()
        def work():
            try:
                scores = []
                for trace_id, output, reference in prepared:
                    expected = set(reference.casefold().split())
                    score = len(expected & set(output.casefold().split())) / len(expected)
                    scores.append(score)
                    db.add(Record(project_id=r.project_id, kind='evaluation', data={'trace_id': trace_id, 'run_id': run.id, 'score': score, 'reference': redact(reference), 'evaluator': 'reference-token-overlap', 'version': '1', 'judgment': 'heuristic, not verified correctness', 'cost': '0'}))
                run.data = {**run.data, 'status': 'completed', 'average_score': sum(scores) / len(scores) if scores else None}
                db.commit()
            except Exception:
                db.rollback()
                run.data = {**run.data, 'status': 'failed'}
                db.commit()
        tasks.add_task(work)
        return {'id': run.id, **run.data}

    @router.get('/v1/evaluation-runs')
    def runs(project_id: str, db: DB, u: CurrentUser):
        access(db, u, project_id)
        return [{'id': r.id, **r.data} for r in db.scalars(select(Record).where(Record.project_id == project_id, Record.kind == 'evaluation_run'))]

    return router
