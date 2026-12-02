import hashlib
import hmac
import os
import re


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def password_hash(value, salt=None):
    salt = salt or os.urandom(16).hex()
    return salt + ':' + hashlib.scrypt(value.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()


def verify(value, hashed):
    return hmac.compare_digest(password_hash(value, hashed.split(':')[0]), hashed)


def redact(value):
    if isinstance(value, dict):
        return {k: '[REDACTED]' if re.search(r'password|secret|authorization|api[_-]?key|access[_-]?token', k, re.IGNORECASE) else redact(v) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v) for v in value]
    if isinstance(value, str):
        return re.sub(r'(?i)(?:Bearer\s+\S+|(?:sk-|ctx_)[A-Za-z0-9_-]{8,})', '[REDACTED]', value)
    return value
