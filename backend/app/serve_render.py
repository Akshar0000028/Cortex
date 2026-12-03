"""Migrate and start the API using the environment supplied by Render."""

import os
import subprocess
import sys


def main():
    database_url = os.environ["RENDER_DATABASE_URL"]
    prefix = "postgresql://"
    if not database_url.startswith(prefix):
        raise RuntimeError("Render did not supply a PostgreSQL connection URL")
    os.environ["DATABASE_URL"] = "postgresql+psycopg://" + database_url[len(prefix):]

    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
    os.execv(
        sys.executable,
        [
            sys.executable, "-m", "uvicorn", "app.main:app",
            "--host", "0.0.0.0", "--port", os.getenv("PORT", "8000"),
        ],
    )


if __name__ == "__main__":
    main()
