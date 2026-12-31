from collections import defaultdict

from sqlalchemy import text

from app.notifications.telegram import render, simulate
from app.services.exchange import latest_rate, in_reais
from app.services.price_analyzer import analyze


def evaluate(db, rows, rate):
    p = rows[-1]
    series = f"demo:{p['product_id']}:{p['variant_id']}:{p['price_mode']}:USD"
    state = db.execute(text("SELECT * FROM alert_state WHERE series=:s"),
                       {"s": series}).mappings().first()
    if state and state["last_id"] == p["id"]:
        return
    old = set(state["conditions"].split(",")) if state else set()
    a = analyze(rows, p["price_mode"], p["target"])
    a.update(current_brl=in_reais(a["current"], rate), brl_per_usd=rate)
    active = list(a["reasons"])
    if a.get("confirmation") == "pending":
        active = sorted(old - {""})
    if (len(rows) >= 3 and rows[-3]["available"] is False
            and rows[-2]["available"] is True and p["available"] is True):
        active.append("restock")
    conditions = ",".join(active)
    db.execute(text("""
        INSERT INTO alert_state(series,last_id,conditions) VALUES (:s,:id,:conditions)
        ON CONFLICT (series) DO UPDATE SET last_id=excluded.last_id,
                                          conditions=excluded.conditions
    """), dict(s=series, id=p["id"], conditions=conditions))
    if set(active) != old - {""}:
        db.execute(text("""
            UPDATE alerts SET status='cancelled',retry_at=NULL
            WHERE series=:s AND status IN ('pending','retry')
        """), {"s": series})
    if not set(active) - old or a.get("confirmation") == "pending":
        return
    db.execute(text("""
        INSERT INTO alerts(product_id,variant_id,alert_type,previous_price,current_price,
            reference_price,discount_percentage,status,dedup_key,series,message)
        VALUES (:pid,:vid,:kind,:previous,:current,:reference,:discount,'pending',:key,:s,:message)
        ON CONFLICT (dedup_key) DO NOTHING
    """), dict(pid=p["product_id"], vid=p["variant_id"], kind=conditions,
               previous=a.get("previous"), current=a["current"], reference=a.get("reference"),
               discount=a.get("discount_pct"), key=f"{series}:{p['id']}", s=series,
               message=render(p, a, active)))


def prepare(engine):
    with engine.begin() as db:
        db.execute(text("SELECT pg_advisory_xact_lock(731106)"))
        groups = defaultdict(list)
        for row in db.execute(text("""
            SELECT h.*,p.title,p.external_id,p.url,p.price_mode,v.sku_id,
                   coalesce(v.target_price,p.target_price) AS target
            FROM price_history h JOIN products p ON p.id=h.product_id
            LEFT JOIN product_variants v ON v.id=h.variant_id
            WHERE p.active AND p.alerts_enabled AND p.source='demo' AND h.country='BR' AND h.currency='USD'
              AND ((h.variant_id IS NULL AND h.offer_type='demo_listing')
                OR (v.active AND h.offer_type='demo_sku'))
            ORDER BY h.collected_at,h.id
        """)).mappings():
            groups[row["product_id"], row["variant_id"]].append(row)
        rate = latest_rate(db)
        for rows in groups.values():
            evaluate(db, rows, rate)


def deliver(engine, send=simulate):
    with engine.begin() as db:
        pending = db.execute(text("""
            SELECT a.id,a.message,
                (SELECT count(*) FROM alert_attempts t WHERE t.alert_id=a.id) + 1 AS attempt
            FROM alerts a JOIN products p ON p.id=a.product_id
            LEFT JOIN product_variants v ON v.id=a.variant_id
            WHERE p.active AND p.alerts_enabled AND p.source='demo' AND (a.variant_id IS NULL OR v.active)
              AND a.currency='USD' AND a.series LIKE 'demo:%' AND split_part(a.series,':',4)=p.price_mode
              AND (a.status='pending' OR (a.status='retry' AND a.retry_at<=now()))
            ORDER BY a.id FOR UPDATE OF a SKIP LOCKED
        """)).mappings().all()
        for row in pending:
            n = row["attempt"]
            try:
                send(row["message"])
                status = "simulated"
            except (OSError, ValueError):
                status = "retry" if n < 3 else "failed"
            params = dict(id=row["id"], n=n, status=status,
                          delay=60 * 2 ** (n - 1) if status == "retry" else None)
            db.execute(text("""
                INSERT INTO alert_attempts(alert_id,attempt,status) VALUES (:id,:n,:status)
            """), params)
            db.execute(text("""
                UPDATE alerts SET status=:status,retry_at=now()+:delay * interval '1 second'
                WHERE id=:id
            """), params)


def process(engine):
    prepare(engine)
    deliver(engine)
