import time
from datetime import timedelta
from .database import RateBucket, SessionLocal, now


def shared_allow(identity, limit, factory=SessionLocal):
    """Atomic PostgreSQL UPSERT. No credentials or client IPs are stored in plaintext."""
    from sqlalchemy.dialects.postgresql import insert
    window = int(time.time()) // 60
    key = f'{identity}:{window}'
    with factory() as db:
        statement = insert(RateBucket).values(id=key, count=1, expires=now() + timedelta(minutes=2))
        statement = statement.on_conflict_do_update(index_elements=['id'], set_={'count': RateBucket.count + 1}).returning(RateBucket.count)
        count = db.scalar(statement)
        db.commit()
        return count <= limit
