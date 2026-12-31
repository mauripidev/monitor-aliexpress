import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import URL

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def configure_logging():
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"),
                        format="%(asctime)s %(levelname)s %(name)s %(message)s")


def database_url():
    return URL.create("postgresql+psycopg", username="monitor",
                      password=os.environ["POSTGRES_PASSWORD"],
                      host=os.getenv("DB_HOST", "127.0.0.1"), port=int(os.getenv("DB_PORT", "55432")), database="monitor")
