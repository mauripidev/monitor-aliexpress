import asyncio
import os
import shutil
import subprocess
from decimal import Decimal
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.main import create_app
from app.services.collector import collect
from app.services.notifications import process


def test_drop_and_restore(postgres, tmp_path):
    engine = postgres.engine
    cfg = Config("alembic.ini")
    cfg.attributes["connection"] = postgres
    command.upgrade(cfg, "head")
    with TestClient(create_app(engine)) as client:
        assert client.get("/health").json()["status"] == "ok"
        assert client.post("/products", json={"product": "16900"}).status_code == 201
        assert len(client.get("/operations").json()["overdue"]) == 1
        postgres.execute(text("""
            WITH cycles AS (
                INSERT INTO collection_logs(cycle_id,status,attempts,started_at)
                SELECT gen_random_uuid(),'ok',1,now()-n*interval '1 day'
                FROM generate_series(1,7) n RETURNING cycle_id,started_at
            )
            INSERT INTO price_history(product_id,country,currency,offer_type,
                                      sale_price,available,cycle_id,collected_at)
            SELECT 1,'BR','USD','demo_listing',245,true,cycle_id,started_at FROM cycles
        """))
        postgres.commit()

        async def drop(batch):
            return {("16900", None): dict(available=True, currency="USD", price=Decimal("179"))}

        assert asyncio.run(collect(engine, fetch=drop))[1] == "ok"
        process(engine)
        event = client.get("/alerts").json()[0]
        assert event["status"] == "simulated" and "26,94%" in event["message"]
        stats = client.get("/operations").json()
        assert stats["overdue"] == [] and stats["official_requests"] == 0

    binary = Path(shutil.which("initdb") or r"C:\Program Files\PostgreSQL\17\bin\initdb.exe")
    url = engine.url
    archive = tmp_path / "monitor.dump"

    def run(tool, db, *args):
        exe = binary.with_name(tool + (".exe" if os.name == "nt" else ""))
        subprocess.run([exe, "-h", url.host, "-p", str(url.port), "-U", url.username,
                        "-d", db, *args], check=True, env=dict(os.environ, PGPASSWORD=url.password))

    run("pg_dump", "postgres", "-Fc", "-f", archive)
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as db:
        db.execute(text("CREATE DATABASE restored"))
    run("pg_restore", "restored", "--exit-on-error", "--no-owner", archive)
    restored = create_engine(url.set(database="restored"))
    try:
        process(restored)
        with restored.connect() as db:
            assert db.scalar(text("SELECT count(*) FROM price_history")) == 8
            assert db.execute(text("SELECT message FROM alerts")).scalars().one() == event["message"]
            assert db.scalar(text("SELECT count(*) FROM alert_attempts")) == 1
    finally:
        restored.dispose()
