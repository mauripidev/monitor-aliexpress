from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from app.api.exchange import router as exchange_router
from app.api.alerts import router as alerts_router
from app.api.products import router
from app.api.prices import router as prices_router
from app.core.config import configure_logging
from app.database.connection import make_engine
from app.repositories.products import Products


def create_app(engine=None):
    @asynccontextmanager
    async def lifespan(app):
        configure_logging()
        db = engine if engine is not None else make_engine()
        try:
            app.state.products = Products(db)
            yield
        finally:
            if engine is None:
                db.dispose()

    api = FastAPI(title="Monitor AliExpress (simulação)", lifespan=lifespan)
    api.include_router(router)
    api.include_router(exchange_router)
    api.include_router(prices_router)
    api.include_router(alerts_router)
    @api.get("/health")
    def health():
        with api.state.products.engine.connect() as conn:
            conn.execute(text("SELECT 1 FROM collection_logs LIMIT 1"))
        return {"status": "ok", "mode": "demo"}

    @api.get("/operations")
    def operations():
        with api.state.products.engine.connect() as conn:
            counts = conn.execute(text("""
                SELECT count(*) AS cycles_24h, coalesce(sum(attempts),0) AS batches_24h,
                       count(*) FILTER (WHERE status IN ('failed','partial')) AS errors_24h
                FROM collection_logs WHERE started_at >= now() - interval '24 hours'
            """)).mappings().one()
            late = conn.execute(text("""
                SELECT p.id, v.sku_id, latest.last_at FROM products p
                LEFT JOIN product_variants v ON p.id=v.product_id
                LEFT JOIN LATERAL (
                    SELECT max(collected_at) AS last_at FROM price_history h
                    WHERE h.currency='USD' AND h.country='BR' AND h.product_id=p.id AND h.variant_id IS NOT DISTINCT FROM v.id
                      AND h.offer_type IN ('demo_listing','demo_sku')
                ) latest ON true
                WHERE p.active AND p.source='demo' AND (v.id IS NULL OR v.active)
                  AND (latest.last_at IS NULL OR latest.last_at < now() -
                      interval '2 minutes' * CASE p.priority WHEN 'baixa' THEN 360
                      WHEN 'normal' THEN 30 WHEN 'alta' THEN 10 ELSE 5 END)
            """)).mappings().all()
        return {**counts, "overdue": [dict(row) for row in late],
                "mode": "demo", "official_requests": 0, "official_quota": None}

    return api


app = create_app()

