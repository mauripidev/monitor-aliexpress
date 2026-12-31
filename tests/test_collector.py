import asyncio
from datetime import UTC, datetime
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.services.collector import collect, demo
from app.workers.scheduler import scheduled


def test_collection(postgres):
    cfg = Config("alembic.ini")
    cfg.attributes["connection"] = postgres
    command.upgrade(cfg, "head")
    postgres.execute(text("""
        INSERT INTO products(external_id,source,priority)
        VALUES ('1','demo','normal'), ('2','demo','alta'), ('3','demo','campanha'),
               ('4','demo','baixa'), ('5','official','normal')
    """))
    postgres.execute(text("INSERT INTO product_variants(product_id,sku_id) VALUES (1,'azul')"))
    postgres.commit()
    engine = postgres.engine

    def run(**kw):
        return asyncio.run(collect(engine, delay=0, **kw))

    calls = []

    async def partial(batch):
        calls.append([p["external_id"] for p in batch])
        if len(calls) > 1:
            await asyncio.sleep(1)
        data = await demo(batch)
        del data["2", None]
        data["3", None]["price"] = 0
        data["4", None]["available"] = False
        return data

    cycle, status = run(fetch=partial, timeout=0.05)
    assert status == "partial"
    assert calls == [["1", "2", "3", "4"], ["2"], ["2"]]
    assert run(cycle=cycle) == (cycle, status)
    assert postgres.execute(text("""
        SELECT product_id,variant_id,available,sale_price IS NULL
        FROM price_history ORDER BY product_id
    """)).all() == [(1, 1, True, False), (4, None, False, True)]
    assert postgres.scalar(text("SELECT attempts FROM collection_logs")) == 3
    postgres.execute(text("UPDATE products SET active=false WHERE id=1"))
    postgres.commit()
    assert run(batch_size=2)[1] == "ok"
    assert postgres.scalar(text("SELECT count(*) FROM price_history")) == 5
    postgres.execute(text("UPDATE products SET active=true WHERE id=1"))
    postgres.commit()
    engine.dispose()
    now = datetime(2026, 1, 1, 0, 30, tzinfo=UTC)
    first = scheduled(engine, now)
    assert first[1] == "ok"
    assert scheduled(engine, now) == first
    assert postgres.scalar(text("SELECT count(*) FROM price_history")) == 8
    assert postgres.scalar(text("SELECT count(*) FROM collection_logs")) == 3
    postgres.execute(text("SELECT pg_advisory_xact_lock(731104)"))
    assert run(cycle=uuid4())[1] == "busy"
    postgres.rollback()
