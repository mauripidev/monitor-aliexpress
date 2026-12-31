from collections import defaultdict
from datetime import timedelta
from statistics import median
from typing import Literal
from app.services.exchange import latest_rate, in_reais

from app.services.price_analyzer import LOCAL
from app.services.deal_detector import Rules, discount
from app.services.collector import collect
from app.services.notifications import process
from decimal import Decimal

from fastapi import APIRouter, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from sqlalchemy import text

from app.services.price_analyzer import analyze

router = APIRouter()



def series(pid, request, sku_id, currency="USD"):
    with request.app.state.products.engine.connect() as db:
        rows = db.execute(text("""
            SELECT h.*, p.price_mode, p.store_id,
                   coalesce(v.target_price, p.target_price) AS target
            FROM price_history h
            JOIN products p ON p.id=h.product_id
            LEFT JOIN product_variants v ON v.id=h.variant_id AND v.product_id=p.id
            WHERE p.id=:pid AND p.source='demo'
              AND h.country='BR' AND h.currency=:currency
              AND ((h.variant_id IS NULL AND h.offer_type='demo_listing' AND :listing)
                OR (v.sku_id=:sku AND h.offer_type='demo_sku'))
            ORDER BY h.collected_at, h.id
        """), dict(pid=pid, currency=currency, sku=sku_id, listing=sku_id is None)).mappings().all()
    if not rows:
        raise HTTPException(404, "Sem histórico para esta série.")
    return rows


@router.get("/products/{pid}/analysis")
def analysis(pid: int, request: Request, sku_id: str | None = None):
    rows = series(pid, request, sku_id)
    last = rows[-1]
    result = analyze(rows, last["price_mode"], last["target"])
    with request.app.state.products.engine.connect() as db:
        rate = latest_rate(db)
    result.update(brl_per_usd=rate, current_brl=in_reais(result["current"],rate),
                  product_id=pid, sku_id=sku_id, store_id=last["store_id"],
                  currency="USD", country="BR", offer_type=last["offer_type"])
    return jsonable_encoder(result, custom_encoder={Decimal: str})




@router.post("/collections/demo")
async def run_demo(request: Request):
    engine = request.app.state.products.engine
    cycle, status = await collect(engine)
    process(engine)
    return {"cycle": cycle, "status": status}


@router.get("/products/{pid}/history")
def history(pid: int, request: Request, sku_id: str | None = None,
            currency: Literal["USD", "BRL"] = "USD"):
    rows = series(pid, request, sku_id, currency)
    field = "sale_price" if rows[-1]["price_mode"] == "item" else "total_price"
    rules = Rules.from_env()
    days = defaultdict(list)
    points = []
    previous = None
    for row in rows:
        when = row["collected_at"].astimezone(LOCAL)
        day = when.date()
        price = row[field] if row["available"] else None
        if price is not None and price.is_finite() and price > 0:
            days[day].append(price)
        else:
            price = None
        points.append((day, when, price, row["cycle_id"]))
    daily = {day: median(values) for day, values in days.items()}
    references = {}
    result = []
    for day, when, price, cycle in points:
        if day not in references:
            sample = [daily[d] for i in range(1, 31)
                      if (d := day - timedelta(days=i)) in daily]
            references[day] = median(sample) if len(sample) >= 7 else None
        ref = references[day]
        promo = False
        if price and ref:
            pct = discount(ref, price)
            promo = pct >= rules.promotion and (pct < rules.extreme or bool(
                previous and previous[0] < when and previous[1] == price and previous[2] != cycle))
        result.append(dict(time=when, currency=currency, price=price, reference=ref, promotion=promo))
        previous = when, price, cycle
    return jsonable_encoder(result, custom_encoder={Decimal: str})
