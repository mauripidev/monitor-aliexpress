from decimal import Decimal

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

router = APIRouter(prefix="/exchange-rates")


class Rate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    brl_per_usd: Decimal = Field(gt=0, max_digits=12, decimal_places=6)


def serialize(row):
    return {**row, "brl_per_usd": str(row["brl_per_usd"])}


@router.get("")
def rates(request: Request):
    with request.app.state.products.engine.connect() as db:
        return [serialize(row) for row in db.execute(text(
            "SELECT * FROM exchange_rates ORDER BY id DESC LIMIT 100"
        )).mappings()]


@router.post("", status_code=201)
def register(rate: Rate, request: Request):
    with request.app.state.products.engine.begin() as db:
        row = db.execute(text("""
            INSERT INTO exchange_rates (brl_per_usd) VALUES (:rate) RETURNING *
        """), {"rate": rate.brl_per_usd}).mappings().one()
        return serialize(row)
