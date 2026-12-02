"""Create PostgreSQL backups and prove restore in a disposable database."""
import argparse
import hashlib
from pathlib import Path
import subprocess
from uuid import uuid4
from datetime import datetime, UTC

parser = argparse.ArgumentParser()
parser.add_argument('--env-file', default='.env')
parser.add_argument('--compose-file', default='docker-compose.production.yml')
sub = parser.add_subparsers(dest='command', required=True)
sub.add_parser('backup').add_argument('--output', default='backups/cortex-' + datetime.now(UTC).strftime('%Y%m%dT%H%M%S%fZ') + '.dump')
sub.add_parser('verify').add_argument('--input', required=True)
args = parser.parse_args()
compose = ['docker', 'compose', '--env-file', args.env_file, '-f', args.compose_file, 'exec', '-T', 'postgres']
if args.command == 'backup':
    target = Path(args.output)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open('xb') as output:
        subprocess.run(compose + ['pg_dump', '-U', 'cortex', '-d', 'cortex', '-Fc'], stdout=output, check=True)
    target.chmod(0o600)
    with target.open('rb') as handle:
        digest = hashlib.file_digest(handle, 'sha256').hexdigest()
    target.with_suffix(target.suffix + '.sha256').write_text(digest + '\n', encoding='utf-8')
    print('Backup created:', target)
else:
    source = Path(args.input)
    with source.open('rb') as handle:
        digest = hashlib.file_digest(handle, 'sha256').hexdigest()
    expected = source.with_suffix(source.suffix + '.sha256').read_text(encoding='utf-8').strip()
    if digest != expected:
        raise SystemExit('Backup checksum mismatch')
    scratch = 'cortex_restore_check_' + uuid4().hex
    subprocess.run(compose + ['createdb', '-U', 'cortex', scratch], check=True)
    try:
        with source.open('rb') as handle:
            subprocess.run(compose + ['pg_restore', '-U', 'cortex', '--exit-on-error', '--no-owner', '--no-privileges', '-d', scratch], stdin=handle, check=True)
        for table in ('users', 'projects', 'traces', 'spans', 'jobs', 'alembic_version'):
            result = subprocess.check_output(compose + ['psql', '-U', 'cortex', '-d', scratch, '-tAc', f'SELECT count(*) FROM {table}']).decode().strip()
            print(table + ':', result)
        print('Restore verification passed; primary database unchanged.')
    finally:
        subprocess.run(compose + ['dropdb', '-U', 'cortex', scratch], check=True)
