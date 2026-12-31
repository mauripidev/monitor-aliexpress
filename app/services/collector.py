import asyncio
from collections import Counter
from decimal import Decimal, InvalidOperation
from itertools import batched
from time import monotonic
from uuid import uuid4

from app.repositories import prices

INTERVALS = {"baixa": 360, "normal": 30, "alta": 10, "campanha": 5}


async def demo(batch):
    return {(p["external_id"], p["sku_id"]): {
        "currency": "USD", "available": True,
        "price": Decimal(int(p["external_id"]) % 10000 + 1000
                         + (150 if p["sku_id"] else 0)) / 100,
    } for p in batch}


def normalize(item):
    if not isinstance(item, dict) or type(item.get("available")) is not bool:
        return None
    if not item["available"]:
        return {"available": False, "price": None}
    try:
        value = Decimal(str(item.get("price")))
        if (item.get("currency") != "USD" or not value.is_finite()
                or not 0 < value < 10**14 or value != value.quantize(Decimal("0.0001"))):
            return None
    except InvalidOperation:
        return None
    return {"available": True, "price": value}


async def collect(engine, cycle=None, priorities=INTERVALS, fetch=demo,
                  batch_size=10, timeout=15, delay=1):
    cycle = cycle or uuid4()
    start = monotonic()
    with engine.begin() as db:
        previous = prices.begin_cycle(db, cycle)
        if previous:
            return cycle, previous
        targets = prices.targets(db, priorities)
        if not targets:
            return cycle, "empty"
        rows, errors, attempts = [], Counter(), 0
        for batch in batched(targets, batch_size):
            pending = {(p["external_id"], p["sku_id"]): p for p in batch}
            for attempt in range(3):
                if attempt:
                    await asyncio.sleep(delay * 2 ** (attempt - 1))
                attempts += 1
                try:
                    response = await asyncio.wait_for(fetch(list(pending.values())), timeout)
                except (TimeoutError, ConnectionError):
                    response = {}
                if not isinstance(response, dict):
                    response = {}
                for key in list(pending):
                    if key not in response:
                        continue
                    p = pending.pop(key)
                    fields = normalize(response[key])
                    if fields is None:
                        errors["invalid"] += 1
                        continue
                    rows.append(dict(product_id=p["product_id"], variant_id=p["variant_id"],
                                     offer="demo_sku" if key[1] else "demo_listing", **fields))
                if not pending:
                    break
            if pending:
                errors["missing"] += len(pending)
        duration = int((monotonic() - start) * 1000)
        return cycle, prices.save(db, cycle, rows, attempts, errors, duration)
