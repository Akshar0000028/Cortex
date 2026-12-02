"""Run with python -m app.worker. Jobs survive API/worker restarts."""
import logging
import signal
import threading
import time
import sys
from datetime import UTC, timedelta
from .config import validate_config
from .database import SessionLocal, WorkerState, now
from .jobs import process_one
from .maintenance import scheduled


def main():
    if '--healthcheck' in sys.argv:
        with SessionLocal() as db:
            state = db.get(WorkerState, 'worker')
            sys.exit(0 if state and state.updated.replace(tzinfo=UTC) > now() - timedelta(seconds=120) else 1)
    validate_config()
    stop = threading.Event()
    for name in ('SIGINT', 'SIGTERM'):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), lambda *_: stop.set())
    last = 0
    while not stop.is_set():
        try:
            if time.monotonic() - last >= 30:
                with SessionLocal() as db:
                    scheduled(db)
                    state = db.get(WorkerState, 'worker')
                    if state:
                        state.updated = now()
                    else:
                        db.add(WorkerState(id='worker', updated=now()))
                    db.commit()
                last = time.monotonic()
            if not process_one():
                stop.wait(1)
        except Exception as exc:
            logging.error('Worker iteration failed: %s', type(exc).__name__)
            stop.wait(2)


if __name__ == '__main__':
    main()
