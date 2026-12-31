from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import text


def latest_rate(db):
    return db.scalar(text("SELECT brl_per_usd FROM exchange_rates ORDER BY id DESC LIMIT 1"))


def in_reais(price, rate):
    if price is None or rate is None:
        return None
    return (price * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
