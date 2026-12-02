import asyncio
import json
import logging
import os
import secrets
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import UTC, timedelta
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from fastapi.exceptions import RequestValidationError
from typing import Literal
from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session as DBSession
from sqlalchemy.exc import IntegrityError
from starlette.concurrency import run_in_threadpool
from .config import production, origins, signups_allowed, validate_config
from .locking import lock

from .database import (
    Base,
    Key,
    Member,
    Project,
    Record,
    Session,
    Span,
    Trace,
    User,
    db_session,
    engine,
    now,
    uid,
)
from .schemas import Batch, Credentials, Name
from .security import digest, password_hash, redact, verify
from .services import compare, diagnose, price, span_json, trace_json

log = logging.getLogger('cortex')
if not log.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter('%(message)s'))
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    log.propagate = False
DUMMY_PASSWORD_HASH = password_hash('unusable-dummy-password')


@asynccontextmanager
async def lifespan(app):
    validate_config()
    from .pricing import rates
    rates(os.getenv('MODEL_PRICING_JSON', '[]'))
    if os.getenv('AUTO_CREATE_SCHEMA', 'false' if production() else 'true') == 'true':
        Base.metadata.create_all(engine)
    yield


app = FastAPI(title='Cortex', version='0.1.0', lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=origins(), allow_credentials=True, allow_methods=['GET', 'POST', 'DELETE'], allow_headers=['Content-Type', 'Authorization'])
DB = Annotated[DBSession, Depends(db_session)]
limits = defaultdict(deque)


@app.exception_handler(IntegrityError)
async def integrity_error(request, exc):
    return JSONResponse(status_code=409, content={'detail': 'Concurrent identifier conflict; retry with the same identifiers'})


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    return JSONResponse(status_code=422, content={'detail': [{'loc': list(e['loc']), 'msg': e['msg'], 'type': e['type']} for e in exc.errors()]})


@app.middleware('http')
async def boundaries(request: Request, call_next):
    started = time.monotonic()
    origin = request.headers.get('origin')
    if request.method in ('POST', 'DELETE'):
        if origin and origin not in origins():
            return JSONResponse({'detail': 'Origin rejected'}, 403)
        if production() and request.cookies.get('cortex_session') and not origin:
            return JSONResponse({'detail': 'Origin required for cookie-authenticated mutations'}, 403)
    # Read the streamed body with a hard cap, including requests without Content-Length.
    if request.method == 'POST':
        chunks, size = [], 0
        async for chunk in request.stream():
            size += len(chunk)
            if size > 2_000_000:
                return JSONResponse({'detail': 'Payload too large'}, 413)
            chunks.append(chunk)
        request._body = b''.join(chunks)
    client_ip = request.client.host if request.client else 'local'
    if os.getenv('TRUST_PROXY') == 'true':
        client_ip = request.headers.get('x-cortex-client-ip', client_ip)
    if production() and request.url.path not in ('/health', '/ready'):
        from .throttle import shared_allow
        identity = digest(client_ip + request.headers.get('authorization', ''))
        budget = int(os.getenv('RATE_LIMIT_PER_MINUTE', '300'))
        if request.url.path.startswith('/v1/auth/') and request.method == 'POST':
            identity = digest('auth:' + client_ip)
            budget = int(os.getenv('AUTH_RATE_LIMIT_PER_MINUTE', '20'))
        try:
            ip_allowed = await run_in_threadpool(shared_allow, digest('ip:' + client_ip), int(os.getenv('IP_RATE_LIMIT_PER_MINUTE', '2000')))
            allowed = ip_allowed and await run_in_threadpool(shared_allow, identity, budget)
        except Exception:
            return JSONResponse({'detail': 'Rate-limit service unavailable'}, 503)
        if not allowed:
            return JSONResponse({'detail': 'Rate limit exceeded'}, 429, headers={'Retry-After': '60'})
    bucket = digest(request.headers.get('authorization', client_ip))
    window = limits[bucket]
    stamp = time.monotonic()
    while window and stamp - window[0] > 60:
        window.popleft()
    if len(window) >= int(os.getenv('RATE_LIMIT_PER_MINUTE', '300')):
        return Response('Rate limit exceeded', 429, headers={'Retry-After': '60'})
    window.append(stamp)
    if len(limits) > 10000:
        expired = [k for k, v in limits.items() if not v or stamp - v[-1] > 60]
        for k in expired:
            del limits[k]
        if len(limits) > 10000:
            limits.clear()
    response = await call_next(request)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Referrer-Policy'] = 'same-origin'
    log.info(json.dumps({'method': request.method, 'path': request.url.path, 'status': response.status_code, 'duration_ms': round((time.monotonic() - started) * 1000)}))
    return response


def user(request: Request, db: DB):
    token = request.cookies.get('cortex_session', '')
    session = db.get(Session, digest(token))
    if not session or session.expires.replace(tzinfo=UTC) < now():
        raise HTTPException(401, 'Login required')
    return db.get(User, session.user_id)


CurrentUser = Annotated[User, Depends(user)]


def access(db, u, project_id, write=False):
    member = db.get(Member, (project_id, u.id))
    if not member or (write and member.role == 'viewer'):
        raise HTTPException(403, 'Project access denied')
    return member


def audit(db, project_id, action, actor):
    db.add(Record(project_id=project_id, kind='audit', data={'action': action, 'actor': actor}))


def login_session(db, u, response):
    token = secrets.token_urlsafe(32)
    db.add(Session(digest=digest(token), user_id=u.id, expires=now() + timedelta(days=7)))
    db.commit()
    response.set_cookie('cortex_session', token, httponly=True, secure=os.getenv('COOKIE_SECURE', 'false') == 'true', samesite='lax', max_age=604800)
    return {'id': u.id, 'email': u.email}


@app.post('/v1/auth/register', status_code=201)
def register(body: Credentials, response: Response, db: DB):
    if not signups_allowed():
        raise HTTPException(403, 'Public registration is disabled; contact the administrator')
    if db.scalar(select(User).where(User.email == body.email.lower())):
        raise HTTPException(409, 'Account already exists')
    u = User(email=body.email.lower(), password=password_hash(body.password))
    db.add(u)
    db.flush()
    return login_session(db, u, response)


@app.post('/v1/auth/login')
def login(body: Credentials, response: Response, db: DB):
    u = db.scalar(select(User).where(User.email == body.email.lower()))
    valid = verify(body.password, u.password if u else DUMMY_PASSWORD_HASH)
    if not u or not valid:
        raise HTTPException(401, 'Invalid credentials')
    return login_session(db, u, response)


@app.get('/v1/auth/me')
def me(u: CurrentUser):
    return {'id': u.id, 'email': u.email}


@app.post('/v1/auth/logout')
def logout(request: Request, response: Response, db: DB):
    db.execute(delete(Session).where(Session.digest == digest(request.cookies.get('cortex_session', ''))))
    db.commit()
    response.delete_cookie('cortex_session')
    return {'ok': True}


@app.get('/v1/projects')
def projects(db: DB, u: CurrentUser):
    return [{'id': p.id, 'name': p.name, 'role': m.role} for p, m in db.execute(select(Project, Member).join(Member, Member.project_id == Project.id).where(Member.user_id == u.id))]


@app.post('/v1/projects', status_code=201)
def create_project(body: Name, db: DB, u: CurrentUser):
    p = Project(name=body.name)
    db.add(p)
    db.flush()
    db.add(Member(project_id=p.id, user_id=u.id, role='owner'))
    audit(db, p.id, 'project.created', u.id)
    db.commit()
    return {'id': p.id, 'name': p.name}


class KeyRequest(Name):
    project_id: str


@app.post('/v1/api-keys', status_code=201)
def create_key(body: KeyRequest, db: DB, u: CurrentUser):
    m = access(db, u, body.project_id, True)
    if m.role not in ('owner', 'admin'):
        raise HTTPException(403, 'Admin role required')
    secret = 'ctx_' + secrets.token_urlsafe(32)
    key = Key(project_id=body.project_id, name=body.name, prefix=secret[:12], digest=digest(secret))
    db.add(key)
    audit(db, body.project_id, 'key.created', u.id)
    db.commit()
    return {'id': key.id, 'secret': secret, 'prefix': key.prefix}


@app.get('/v1/api-keys')
def keys(project_id: str, db: DB, u: CurrentUser):
    access(db, u, project_id)
    return [{'id': k.id, 'name': k.name, 'prefix': k.prefix, 'revoked': bool(k.revoked)} for k in db.scalars(select(Key).where(Key.project_id == project_id))]


@app.delete('/v1/api-keys/{key_id}')
def revoke(key_id: str, db: DB, u: CurrentUser):
    key = db.get(Key, key_id)
    if not key:
        raise HTTPException(404, 'Key not found')
    if access(db, u, key.project_id, True).role not in ('owner', 'admin'):
        raise HTTPException(403, 'Admin role required')
    key.revoked = 1
    audit(db, key.project_id, 'key.revoked', u.id)
    db.commit()
    return {'ok': True}


def store_batch(db, project_id, body):
    lock(db, 'ingestion-relationships')
    accepted = 0
    # Preload relationships once per batch instead of querying for every span.
    from sqlalchemy import or_
    incoming = {s.id for t in body.traces for s in t.spans}
    parent_ids = {s.parent_id for t in body.traces for s in t.spans if s.parent_id}
    trace_ids = {t.id for t in body.traces}
    loaded = list(db.scalars(select(Span).where(or_(Span.id.in_(incoming | parent_ids), Span.parent_id.in_(incoming), Span.trace_id.in_(trace_ids)))))
    known = {s.id: s for s in loaded}
    children = defaultdict(list)
    for s in loaded:
        children[s.parent_id].append(s)
    incoming_owners = {}
    for t in body.traces:
        for s in t.spans:
            if s.id in incoming_owners and incoming_owners[s.id] != t.id:
                raise HTTPException(409, 'Span identifier conflict within batch')
            incoming_owners[s.id] = t.id
    for t in body.traces:
        old = db.get(Trace, t.id)
        if old and old.project_id != project_id:
            raise HTTPException(409, 'Trace identifier conflict')
        if not old:
            old = Trace(id=t.id, project_id=project_id, agent=t.agent, environment=t.environment, session_id=t.session_id, started=t.started.astimezone(UTC), status=t.status, data=redact(t.model_dump(mode='json', exclude={'spans'})))
            db.add(old)
            db.flush()
        else:
            old.status = t.status
            old.data = redact(t.model_dump(mode='json', exclude={'spans'}))
        existing = [s for s in known.values() if s.trace_id == t.id]
        unique_new = {s.id: s for s in t.spans if s.id not in known}
        if len(existing) + len(unique_new) > int(os.getenv('MAX_SPANS_PER_TRACE', '10000')):
            raise HTTPException(413, 'Trace span limit exceeded')
        stored_bytes = sum(len(json.dumps(s.data, separators=(',', ':')).encode()) for s in existing)
        incoming_bytes = sum(len(s.model_dump_json().encode()) for s in unique_new.values())
        if stored_bytes + incoming_bytes > int(os.getenv('MAX_TRACE_BYTES', '2000000')):
            raise HTTPException(413, 'Trace storage limit exceeded')
        parents = {s.id: s.parent_id for s in existing}
        parents.update({s.id: s.parent_id for s in t.spans})
        for start in parents:
            seen, node = set(), start
            while node in parents:
                if node in seen:
                    raise HTTPException(422, 'Span cycle detected')
                seen.add(node)
                node = parents[node]
        for s in t.spans:
            found = known.get(s.id)
            if found:
                if found.project_id != project_id or found.trace_id != t.id:
                    raise HTTPException(409, 'Span identifier conflict')
                continue
            if s.parent_id:
                parent = known.get(s.parent_id)
                if parent and (parent.trace_id != t.id or parent.project_id != project_id):
                    raise HTTPException(409, 'Invalid parent relationship')
                if s.parent_id in incoming_owners and incoming_owners[s.parent_id] != t.id:
                    raise HTTPException(409, 'Invalid parent relationship within batch')
            # Catch a late parent being attached after its child arrived in another trace.
            if any(child.trace_id != t.id or child.project_id != project_id for child in children[s.id]):
                raise HTTPException(409, 'Invalid late parent relationship')
            row = Span(id=s.id, trace_id=t.id, project_id=project_id, parent_id=s.parent_id, name=s.name, kind=s.kind, started=s.started.astimezone(UTC), duration_ms=s.duration_ms, status=s.status, input_tokens=s.input_tokens, output_tokens=s.output_tokens, cost=price(s), data=redact(s.model_dump(mode='json')))
            db.add(row)
            known[s.id] = row
            children[s.parent_id].append(row)
            accepted += 1
        db.flush()
    return accepted


@app.post('/v1/ingest')
def ingest(body: Batch, request: Request, db: DB):
    raw = request.headers.get('authorization', '').removeprefix('Bearer ')
    key = db.scalar(select(Key).where(Key.digest == digest(raw), Key.revoked == 0))
    if not key:
        raise HTTPException(401, 'Invalid API key')
    accepted = store_batch(db, key.project_id, body)
    db.commit()
    return {'accepted_spans': accepted}


class OtlpRequest(BaseModel):
    resourceSpans: list[dict] = Field(max_length=100)


@app.post('/v1/otlp/v1/traces')
def otlp_ingest(body: OtlpRequest, request: Request, db: DB):
    from .otlp import convert
    try:
        batch = Batch.model_validate(convert(body.model_dump()))
    except (ValueError, KeyError, TypeError, OverflowError) as exc:
        raise HTTPException(422, 'Invalid or unsupported OTLP JSON payload') from exc
    ingest(batch, request, db)
    return {}


def load_trace(db, u, trace_id):
    t = db.get(Trace, trace_id)
    if not t:
        raise HTTPException(404, 'Trace not found')
    access(db, u, t.project_id)
    spans = list(db.scalars(select(Span).where(Span.trace_id == t.id).order_by(Span.started)))
    return t, spans


@app.get('/v1/traces')
def traces(project_id: str, db: DB, u: CurrentUser, q: str = '', status: str = '', environment: str = '', limit: int = 30, offset: int = 0, sort: str = 'started', direction: str = 'desc', model: str = '', agent: str = '', days: int | None = None):
    access(db, u, project_id)
    if not 1 <= limit <= 100 or offset < 0:
        raise HTTPException(422, 'Invalid pagination')
    query = select(Trace).where(Trace.project_id == project_id)
    if sort not in ('started', 'agent', 'status') or direction not in ('asc', 'desc'):
        raise HTTPException(422, 'Unsupported sort')
    if days is not None:
        if not 1 <= days <= 365:
            raise HTTPException(422, 'Invalid days')
        query = query.where(Trace.started >= now() - timedelta(days=days))
    if agent:
        query = query.where(Trace.agent == agent)
    if model:
        query = query.where(Trace.id.in_(select(Span.trace_id).where(Span.project_id == project_id, Span.data['model'].as_string() == model)))
    if q:
        query = query.where(Trace.agent.ilike('%' + q + '%'))
    if status:
        query = query.where(Trace.status == status)
    if environment:
        query = query.where(Trace.environment == environment)
    from sqlalchemy import func
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    column = getattr(Trace, sort)
    rows = list(db.scalars(query.order_by(column.desc() if direction == 'desc' else column.asc(), Trace.id).limit(limit).offset(offset)))
    all_spans = list(db.scalars(select(Span).where(Span.trace_id.in_([t.id for t in rows])))) if rows else []
    grouped = defaultdict(list)
    for s in all_spans:
        grouped[s.trace_id].append(s)
    return {'items': [trace_json(t, grouped[t.id]) for t in rows], 'total': total}


@app.get('/v1/traces/{trace_id}')
def detail(trace_id: str, db: DB, u: CurrentUser):
    t, spans = load_trace(db, u, trace_id)
    return {**trace_json(t, spans), 'spans': [span_json(s) for s in spans]}


@app.get('/v1/spans/{span_id}')
def get_span(span_id: str, db: DB, u: CurrentUser):
    s = db.get(Span, span_id)
    if not s:
        raise HTTPException(404, 'Span not found')
    access(db, u, s.project_id)
    return span_json(s)


@app.get('/v1/analytics/{view}')
def analytics(view: str, project_id: str, db: DB, u: CurrentUser, environment: str = '', days: int = 7):
    access(db, u, project_id)
    if view not in ('overview', 'cost', 'latency', 'errors'):
        raise HTTPException(404, 'Analytics view not found')
    if not 1 <= days <= 365:
        raise HTTPException(422, 'Invalid days')
    from .analytics import overview
    return overview(db, project_id, environment, days)


@app.get('/v1/agents')
def agents(project_id: str, db: DB, u: CurrentUser):
    access(db, u, project_id)
    from sqlalchemy import func
    return [{'name': n, 'executions': count} for n, count in db.execute(select(Trace.agent, func.count()).where(Trace.project_id == project_id).group_by(Trace.agent))]


@app.get('/v1/sessions')
def sessions(project_id: str, db: DB, u: CurrentUser):
    access(db, u, project_id)
    return list(db.scalars(select(Trace.session_id).where(Trace.project_id == project_id, Trace.session_id.is_not(None)).distinct()))


class Comparison(BaseModel):
    left: str
    right: str


@app.post('/v1/traces/compare')
def diff(body: Comparison, db: DB, u: CurrentUser):
    a, sa = load_trace(db, u, body.left)
    b, sb = load_trace(db, u, body.right)
    if a.project_id != b.project_id:
        raise HTTPException(422, 'Choose traces from the same project')
    return {'left': trace_json(a, sa), 'right': trace_json(b, sb), 'spans': compare(sa, sb)}


@app.post('/v1/traces/{trace_id}/diagnose')
def diagnosis(trace_id: str, db: DB, u: CurrentUser):
    _, spans = load_trace(db, u, trace_id)
    return diagnose(spans)


class ReplayRequest(BaseModel):
    mode: str = 'recorded'
    adapter: str | None = None
    input: str | None = Field(default=None, max_length=10000)
    request_id: str | None = Field(default=None, min_length=8, max_length=128, pattern=r'^[A-Za-z0-9_-]+$')
    authorize_side_effects: bool = False
    configuration: dict = Field(default_factory=dict)

    @field_validator('configuration')
    @classmethod
    def bounded_configuration(cls, value):
        if len(json.dumps(value, allow_nan=False).encode()) > 50000:
            raise ValueError('Replay configuration is too large')
        return value


@app.get('/v1/replay-adapters')
def replay_adapters(u: CurrentUser):
    from .remote_replay import registry
    return [{'name': a.name, 'side_effecting': a.side_effecting} for a in registry().values()]


@app.post('/v1/traces/{trace_id}/replay')
def replay(trace_id: str, body: ReplayRequest, db: DB, u: CurrentUser):
    t, ss = load_trace(db, u, trace_id)
    access(db, u, t.project_id, True)
    if body.mode == 'live':
        if body.adapter not in ('local-research', 'local-rag', 'local-support'):
            from .remote_replay import registry, execute as execute_remote
            adapter = registry().get(body.adapter)
            if not adapter or not body.request_id:
                raise HTTPException(422, 'Choose a configured adapter and supply a unique request_id')
            if adapter.side_effecting and (not body.authorize_side_effects or access(db, u, t.project_id).role not in ('owner', 'admin')):
                raise HTTPException(403, 'Side-effecting replay requires explicit owner/admin authorization')
            from uuid import uuid5, NAMESPACE_URL
            replay_id = str(uuid5(NAMESPACE_URL, f'cortex-replay:{t.project_id}:{body.request_id}'))
            fingerprint = digest(json.dumps({'trace': trace_id, 'adapter': body.adapter, 'input': body.input, 'configuration': body.configuration}, sort_keys=True))
            lock(db, 'remote-replay:' + replay_id)
            previous = db.get(Record, replay_id)
            if previous:
                if previous.data.get('fingerprint') != fingerprint:
                    raise HTTPException(409, 'Request ID already belongs to different replay inputs')
                if previous.data.get('trace_id'):
                    return {'trace_id': previous.data['trace_id'], 'mode': 'live-remote', 'reused': True}
                raise HTTPException(409, 'Replay is running or its external outcome is unknown; it will not be repeated automatically')
            run = Record(id=replay_id, project_id=t.project_id, kind='replay', data={'original': trace_id, 'mode': 'live-remote', 'adapter': adapter.name, 'status': 'running', 'fingerprint': fingerprint})
            db.add(run)
            db.commit()
            try:
                data = execute_remote(adapter, body.input if body.input is not None else str(t.data.get('input', '')), trace_id, body.request_id, body.configuration)
                store_batch(db, t.project_id, Batch.model_validate({'traces': [data]}))
                run.data = {**run.data, 'trace_id': data['id'], 'status': 'completed'}
                db.commit()
            except Exception as exc:
                db.rollback()
                run = db.get(Record, replay_id)
                run.data = {**run.data, 'status': 'unknown', 'error': type(exc).__name__}
                db.commit()
                raise HTTPException(502, 'Adapter failed; external effects may have occurred. Inspect the adapter before retrying with a new request ID.') from exc
            return {'trace_id': data['id'], 'mode': 'live-remote', 'adapter': adapter.name}
        from .replay import execute
        data = execute(body.adapter, body.input if body.input is not None else str(t.data.get('input', '')))
        data['tags'].append(f'original:{trace_id}')
        store_batch(db, t.project_id, Batch.model_validate({'traces': [data]}))
        db.add(Record(project_id=t.project_id, kind='replay', data={'original': trace_id, 'trace_id': data['id'], 'mode': 'live-local', 'adapter': body.adapter, 'external_calls': 0}))
        db.commit()
        return {'trace_id': data['id'], 'mode': 'live-local', 'note': 'Executed allowlisted local workflow; no external effects or model charges.'}
    if body.mode != 'recorded':
        raise HTTPException(422, 'Unsupported replay mode')
    mapping = {s.id: uid() for s in ss}
    data = {**t.data, 'id': uid(), 'environment': 'recorded-replay', 'started': now().isoformat(), 'tags': ['recorded-replay', f'original:{trace_id}'],
            'spans': [{**span_json(s), 'id': mapping[s.id], 'parent_id': mapping.get(s.parent_id)} for s in ss]}
    store_batch(db, t.project_id, Batch.model_validate({'traces': [data]}))
    db.add(Record(project_id=t.project_id, kind='replay', data={'original': trace_id, 'trace_id': data['id'], 'mode': 'recorded', 'external_calls': 0}))
    db.commit()
    return {'trace_id': data['id'], 'mode': 'recorded', 'note': 'Recorded data reconstruction; timings and token counts are copied, not newly incurred.'}


class EvaluationRequest(BaseModel):
    trace_id: str
    reference: str = Field(min_length=1, max_length=10000)

    @field_validator('reference')
    @classmethod
    def nonempty_reference(cls, value):
        if not value.strip():
            raise ValueError('Reference must contain words')
        return value


@app.post('/v1/evaluations')
def evaluate(body: EvaluationRequest, db: DB, u: CurrentUser):
    t, _ = load_trace(db, u, body.trace_id)
    access(db, u, t.project_id, True)
    actual = str(t.data.get('output', '')).casefold().split()
    expected = set(body.reference.casefold().split())
    score = len(set(actual) & expected) / len(expected)
    r = Record(project_id=t.project_id, kind='evaluation', data={'trace_id': t.id, 'score': score, 'reference': redact(body.reference), 'evaluator': 'reference-token-overlap', 'version': '1', 'judgment': 'heuristic, not verified correctness', 'cost': '0'})
    db.add(r)
    db.commit()
    return {'id': r.id, **r.data}


class DatasetRequest(Name):
    project_id: str
    items: list[dict] = Field(default_factory=list, max_length=1000)


@app.post('/v1/datasets')
def dataset(body: DatasetRequest, db: DB, u: CurrentUser):
    access(db, u, body.project_id, True)
    r = Record(project_id=body.project_id, kind='dataset', data={'name': body.name, 'version': 1, 'items': redact(body.items)})
    db.add(r)
    db.commit()
    return {'id': r.id, **r.data}


@app.get('/v1/evaluations')
@app.get('/v1/datasets')
@app.get('/v1/alerts')
def records(request: Request, project_id: str, db: DB, u: CurrentUser, limit: int = 100, offset: int = 0):
    access(db, u, project_id)
    if not 1 <= limit <= 100 or offset < 0:
        raise HTTPException(422, 'Invalid pagination')
    kind = {'evaluations': 'evaluation', 'datasets': 'dataset', 'alerts': 'alert'}[request.url.path.split('/')[-1]]
    return [{'id': r.id, 'created': r.created.isoformat(), **{k: v for k, v in r.data.items() if k != 'webhook_url'}, 'webhook_configured': bool(r.data.get('webhook_url'))} for r in db.scalars(select(Record).where(Record.project_id == project_id, Record.kind == kind).order_by(Record.created.desc()).limit(limit).offset(offset))]


@app.post('/v1/projects/{project_id}/demo')
def seed_demo(project_id: str, db: DB, u: CurrentUser):
    access(db, u, project_id, True)
    from .demo import demo_batch
    existing = db.scalar(select(Trace).where(Trace.project_id == project_id, Trace.environment == 'demo'))
    if existing:
        raise HTTPException(409, 'Demo data already exists in this project')
    count = store_batch(db, project_id, demo_batch())
    audit(db, project_id, 'demo.seeded', u.id)
    db.commit()
    return {'accepted_spans': count}


class AlertRequest(Name):
    project_id: str
    metric: str = Field(pattern='^(error_rate|p95|tokens|known_cost|evaluation_score|tool_failure_rate)$')
    threshold: float = Field(ge=0, allow_inf_nan=False)
    direction: Literal['above', 'below'] = 'above'
    severity: Literal['info', 'warning', 'error', 'critical'] = 'warning'
    webhook_url: str | None = Field(default=None, max_length=2048)
    window_days: int = Field(default=1, ge=1, le=30)
    cooldown_minutes: int = Field(default=60, ge=1, le=1440)

    @field_validator('webhook_url')
    @classmethod
    def safe_destination(cls, value):
        if value:
            from .webhooks import endpoint
            endpoint(value)
        return value


@app.post('/v1/alerts')
def create_alert(body: AlertRequest, db: DB, u: CurrentUser):
    access(db, u, body.project_id, True)
    r = Record(project_id=body.project_id, kind='alert', data=body.model_dump(exclude={'project_id'}))
    db.add(r)
    db.commit()
    return {'id': r.id, **{k: v for k, v in r.data.items() if k != 'webhook_url'}, 'webhook_configured': bool(r.data.get('webhook_url'))}


@app.post('/v1/alerts/{alert_id}/check')
def check_alert(alert_id: str, db: DB, u: CurrentUser):
    r = db.get(Record, alert_id)
    if not r or r.kind != 'alert':
        raise HTTPException(404, 'Alert not found')
    access(db, u, r.project_id, True)
    from .alerts import evaluate_rule
    result = evaluate_rule(db, r)
    db.commit()
    return result


@app.get('/v1/alert-events')
def alert_events(project_id: str, db: DB, u: CurrentUser):
    access(db, u, project_id)
    return [{'id': r.id, **r.data} for r in db.scalars(select(Record).where(Record.project_id == project_id, Record.kind == 'alert_event').order_by(Record.created.desc()).limit(100))]


@app.get('/v1/jobs')
def jobs(project_id: str, db: DB, u: CurrentUser):
    from .database import Job
    access(db, u, project_id)
    return [{'id': job.id, 'kind': job.kind, 'status': job.status, 'attempts': job.attempts, 'error': job.last_error, 'created': job.created.isoformat()} for job in db.scalars(select(Job).where(Job.project_id == project_id).order_by(Job.created.desc()).limit(100))]


@app.post('/v1/alert-events/{event_id}/acknowledge')
def acknowledge(event_id: str, db: DB, u: CurrentUser):
    r = db.get(Record, event_id)
    if not r or r.kind != 'alert_event':
        raise HTTPException(404, 'Event not found')
    access(db, u, r.project_id, True)
    r.data = {**r.data, 'status': 'acknowledged'}
    db.commit()
    return {'id': r.id, **r.data}


@app.post('/v1/alert-events/{event_id}/resolve')
def resolve_event(event_id: str, db: DB, u: CurrentUser):
    r = db.get(Record, event_id)
    if not r or r.kind != 'alert_event':
        raise HTTPException(404, 'Event not found')
    access(db, u, r.project_id, True)
    r.data = {**r.data, 'status': 'resolved', 'resolved_at': now().isoformat()}
    audit(db, r.project_id, 'alert.resolved', u.id)
    db.commit()
    return {'id': r.id, **r.data}


@app.get('/v1/events/stream')
async def events(project_id: str, db: DB, u: CurrentUser):
    access(db, u, project_id)
    db.rollback()  # Do not hold a database connection for the lifetime of the stream.
    async def stream():
        # Polling-backed SSE works across API processes without an in-memory event bus.
        for _ in range(30):
            yield 'event: refresh\ndata: ' + json.dumps({'project_id': project_id}) + '\n\n'
            await asyncio.sleep(2)
    return StreamingResponse(stream(), media_type='text/event-stream', headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'})


@app.get('/health')
def health():
    return {'status': 'ok'}


@app.get('/ready')
def ready(db: DB):
    try:
        db.execute(text('SELECT 1'))
        if production() and db.scalar(text('SELECT version_num FROM alembic_version')) != '0003':
            raise RuntimeError('Migration required')
    except Exception as exc:
        raise HTTPException(503, 'Database or schema is not ready') from exc
    return {'status': 'ready'}


from .administration import routes  # noqa: E402
app.include_router(routes(DB, CurrentUser, access, audit))
from .evaluations import routes as evaluation_routes  # noqa: E402
app.include_router(evaluation_routes(DB, CurrentUser, access, load_trace))
