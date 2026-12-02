"""Generate ephemeral CI-only configuration without printing secrets."""
from pathlib import Path
import secrets

target = Path('.runtime/ci.env')
target.parent.mkdir(exist_ok=True)
target.write_text('CORTEX_DOMAIN=localhost\nALLOW_SIGNUPS=true\nPOSTGRES_PASSWORD=' + secrets.token_urlsafe(32) + '\nWEBHOOK_SIGNING_SECRET=' + secrets.token_urlsafe(32) + '\n', encoding='utf-8')
target.chmod(0o600)
print('Ephemeral CI configuration created.')
