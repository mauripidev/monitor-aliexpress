"""Backup the Compose database or verify a dump in a separate disposable database."""
import argparse
from datetime import datetime, UTC
from pathlib import Path
import subprocess
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def pg(tool, *args, **kwargs):
    subprocess.run(["docker", "compose", "exec", "-T", "db", tool, "-U", "monitor",
                    *args], cwd=ROOT, check=True, **kwargs)


def backup():
    folder = ROOT / "backups"
    folder.mkdir(exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    archive = folder / f"monitor-{stamp}.dump"
    partial = archive.with_suffix(".partial")
    with partial.open("xb") as output:
        pg("pg_dump", "-Fc", "-d", "monitor", stdout=output)
    partial.rename(archive)
    return archive


def verify(archive):
    name = "check_" + uuid4().hex
    with archive.open("rb") as source:
        pg("createdb", name)
        try:
            pg("pg_restore", "--exit-on-error", "--no-owner", "-d", name, stdin=source)
            pg("psql", "-d", name, "-v", "ON_ERROR_STOP=1", "-c",
               "SELECT version_num, (SELECT count(*) FROM products) AS products,"
               " (SELECT count(*) FROM price_history) AS observations,"
               " (SELECT count(*) FROM alerts) AS alerts FROM alembic_version")
        finally:
            pg("dropdb", name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", type=Path, help="Verify an existing trusted dump")
    args = parser.parse_args()
    path = args.verify or backup()
    print(path, flush=True)
    verify(path)
