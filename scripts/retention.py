"""Operator maintenance: dry run by default."""
import argparse
import sys
from datetime import timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from app.database import Record, SessionLocal, Span, Trace, now
from sqlalchemy import delete, select

parser = argparse.ArgumentParser()
parser.add_argument('--days', type=int, required=True)
parser.add_argument('--apply', action='store_true')
args = parser.parse_args()
if args.days < 1:
    parser.error('days must be positive')
with SessionLocal() as db:
    ids = list(db.scalars(select(Trace.id).where(Trace.started < now() - timedelta(days=args.days))))
    print({'eligible_traces': len(ids), 'applied': args.apply})
    if args.apply and ids:
        projects = set(db.scalars(select(Trace.project_id).where(Trace.id.in_(ids))))
        db.execute(delete(Span).where(Span.trace_id.in_(ids)))
        db.execute(delete(Trace).where(Trace.id.in_(ids)))
        for pid in projects:
            db.add(Record(project_id=pid, kind='audit', data={'action': 'retention.applied', 'days': args.days}))
        db.commit()
