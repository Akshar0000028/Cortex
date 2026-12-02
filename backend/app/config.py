"""Fail closed for production-only configuration; development stays local and simple."""
import os
from urllib.parse import urlsplit


def production():
    return os.getenv('APP_ENV', 'development') == 'production'


def origins():
    return [part.strip() for part in os.getenv('CORS_ORIGINS', 'http://localhost:3000').split(',') if part.strip()]


def validate_config():
    from .remote_replay import registry
    registry()
    if not production():
        return
    if not os.getenv('DATABASE_URL', '').startswith('postgresql') and not os.getenv('DB_HOST'):
        raise RuntimeError('Production requires PostgreSQL')
    if os.getenv('COOKIE_SECURE') != 'true':
        raise RuntimeError('Production requires COOKIE_SECURE=true')
    allowed = origins()
    if not allowed or any(urlsplit(o).scheme != 'https' or not urlsplit(o).hostname or urlsplit(o).path or '*' in o for o in allowed):
        raise RuntimeError('Production requires exact HTTPS CORS origins without paths or wildcards')
    if os.getenv('AUTO_CREATE_SCHEMA', 'false') != 'false':
        raise RuntimeError('Production requires migrations; set AUTO_CREATE_SCHEMA=false')
    if os.getenv('WEBHOOK_ALLOWED_HOSTS') and len(os.getenv('WEBHOOK_SIGNING_SECRET', '')) < 32:
        raise RuntimeError('Configured webhooks require a signing secret of at least 32 characters')


def signups_allowed():
    return os.getenv('ALLOW_SIGNUPS', 'false' if production() else 'true') == 'true'
