import os
import secrets
import shutil
import socket
import subprocess

from pathlib import Path


import pytest
import sqlalchemy as sa




@pytest.fixture
def postgres(tmp_path):
    binary = shutil.which("initdb") or r"C:\Program Files\PostgreSQL\17\bin\initdb.exe"
    if not Path(binary).is_file():
        pytest.skip("PostgreSQL 17 binaries required")
    pg_ctl = Path(binary).with_name("pg_ctl.exe" if os.name == "nt" else "pg_ctl")
    data = tmp_path / "data"
    password = secrets.token_hex(20)
    pw = tmp_path / "pw"
    pw.write_text(password + "\n", encoding="ascii")
    subprocess.run([binary, "--no-sync", "-D", data, "-U", "monitor", "-A", "scram-sha-256",
                    "--pwfile", pw, "--locale=C", "-E", "UTF8"], check=True)
    pw.unlink()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    ctl = [pg_ctl, "-D", data, "-w"]
    subprocess.run([*ctl, "-l", tmp_path / "server.log", "-o",
                    f"-h 127.0.0.1 -p {port}", "start"], check=True)
    try:
        url = sa.URL.create("postgresql+psycopg", username="monitor", password=password,
                            host="127.0.0.1", port=port, database="postgres")
        with sa.create_engine(url, poolclass=sa.pool.NullPool).connect() as conn:
            yield conn
    finally:
        subprocess.run([*ctl, "-m", "fast", "stop"], check=True)



