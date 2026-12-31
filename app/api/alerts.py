from datetime import datetime, date, time, timedelta

from fastapi import APIRouter, Request
from sqlalchemy import text

from app.services.notifications import process
from app.services.price_analyzer import LOCAL

router = APIRouter(prefix="/alerts")


@router.get("")
def alerts(request: Request):
    with request.app.state.products.engine.connect() as db:
        return [dict(row) for row in db.execute(text("""
            SELECT a.id,a.currency,product_id,variant_id,alert_type,message,a.created_at,a.status,retry_at,
                (SELECT count(*) FROM alert_attempts WHERE alert_id=a.id) AS attempts
            FROM alerts a WHERE series LIKE 'demo:%' ORDER BY a.id DESC LIMIT 100
        """)).mappings()]


@router.post("/simulate")
def simulate(request: Request):
    process(request.app.state.products.engine)
    return alerts(request)


@router.get("/daily")
def daily(request: Request, day: date | None = None):
    day = day or datetime.now(LOCAL).date()
    start = datetime.combine(day, time.min, tzinfo=LOCAL)
    with request.app.state.products.engine.connect() as db:
        rows = db.execute(text("""
            SELECT alert_type,status,count(*) AS quantity
            FROM alerts WHERE series LIKE 'demo:%' AND created_at>=:start AND created_at<:end
            GROUP BY alert_type,status ORDER BY alert_type,status
        """), dict(start=start, end=start + timedelta(days=1))).mappings().all()
    return {"day": day, "total": sum(r["quantity"] for r in rows),
            "groups": [dict(row) for row in rows]}
