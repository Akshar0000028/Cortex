from sqlalchemy import text


def lock(db, name):
    """Transaction advisory locks also cover absent/out-of-order identifiers."""
    if db.bind.dialect.name == 'postgresql':
        db.execute(text('SELECT pg_advisory_xact_lock(hashtextextended(:name, 0))'), {'name': name})
