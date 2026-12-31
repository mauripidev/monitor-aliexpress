import argparse
import asyncio
import logging
from datetime import UTC, datetime
from uuid import UUID, uuid5, NAMESPACE_URL

from pathlib import Path
from tempfile import gettempdir
from threading import Event

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import text

from app.core.config import configure_logging
from app.database.connection import make_engine
from app.services.notifications import process
from app.services.collector import INTERVALS, collect


def scheduled(engine, now=None):
    minute = int((now or datetime.now(UTC)).timestamp()) // 60
    slot = minute - minute % 5
    priorities = [key for key, interval in INTERVALS.items() if slot % interval == 0]
    cycle = uuid5(NAMESPACE_URL, f"monitor-aliexpress/demo/{slot}")
    result = asyncio.run(collect(engine, cycle, priorities))
    logging.info("Ciclo simulado %s: %s", *result)
    process(engine)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["once", "run"])
    parser.add_argument("--cycle", type=UUID)
    args = parser.parse_args()
    if args.cycle and args.mode != "once":
        parser.error("--cycle requer once")
    configure_logging()
    engine = make_engine()
    try:
        if args.mode == "once":
            cycle, status = asyncio.run(collect(engine, args.cycle))
            process(engine)
            print(cycle, status)
            return int(status not in ("ok", "empty"))
        scheduler = BackgroundScheduler(timezone=UTC)
        scheduler.add_job(scheduled, "cron", minute="*/5", args=[engine],
                          coalesce=True, max_instances=1, misfire_grace_time=60)
        with engine.connect() as leader:
            if not leader.scalar(text("SELECT pg_try_advisory_lock(731108)")):
                raise SystemExit("Outro agendador já está ativo.")
            leader.commit()
            heartbeat = Path(gettempdir()) / "monitor-worker"
            scheduler.start()
            try:
                while scheduler.running:
                    leader.execute(text("SELECT 1"))
                    leader.commit()
                    heartbeat.touch()
                    Event().wait(15)
            except KeyboardInterrupt:
                pass
            finally:
                scheduler.shutdown()
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())


