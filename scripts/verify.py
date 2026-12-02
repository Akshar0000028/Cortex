"""Run required local checks in order and stop at the first failure."""
import os
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
env = {**os.environ, 'PYTEST_DISABLE_PLUGIN_AUTOLOAD': '1'}
npm = 'npm.cmd' if os.name == 'nt' else 'npm'
checks = [
    ([sys.executable, '-m', 'ruff', 'check', '--config', 'pyproject.toml', 'backend', 'packages/python-sdk'], root),
    ([sys.executable, '-m', 'pytest', '-p', 'no:cacheprovider', 'backend/tests', '-q'], root),
    ([npm, 'run', 'lint'], root / 'frontend'),
    ([npm, 'test'], root / 'frontend'),
    ([npm, 'run', 'build'], root / 'frontend'),
]
for command, cwd in checks:
    print('Running:', ' '.join(command), flush=True)
    subprocess.run(command, cwd=cwd, env=env, check=True)
