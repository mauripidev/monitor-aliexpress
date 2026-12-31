from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app


def test_currency_transition(postgres):
    cfg = Config("alembic.ini")
    cfg.attributes["connection"] = postgres
    command.upgrade(cfg, "0004")
    postgres.execute(text("""
        INSERT INTO products(external_id,source,target_price) VALUES ('90001','demo',100)
    """))
    postgres.execute(text("""
        WITH c AS (INSERT INTO collection_logs(cycle_id,status,attempts)
                   VALUES(gen_random_uuid(),'ok',1) RETURNING cycle_id)
        INSERT INTO price_history(product_id,country,currency,offer_type,sale_price,available,cycle_id)
        SELECT 1,'BR','BRL','demo_listing',70,true,cycle_id FROM c
    """))
    postgres.commit()
    command.upgrade(cfg, "head")
    with TestClient(create_app(postgres.engine)) as client:
        product = client.get("/products/1").json()
        assert product["target_price"] is None
        assert product["legacy_target_brl"] == "100.0000"
        assert client.get("/products/1/history?currency=BRL").json()[0]["price"] == "70.0000"
        assert client.get("/products/1/history").status_code == 404
        assert client.post("/collections/demo").json()["status"] == "ok"
        path = "/products/1/analysis"
        first = client.get(path).json()
        assert first["currency"] == "USD" and first["current"] == "10.0100"
        assert first["current_brl"] is None and first["previous"] is None
        for rate in ("0", "-1", "1.1234567", "NaN"):
            assert client.post("/exchange-rates", json={"brl_per_usd": rate}).status_code == 422
        for rate, equivalent in [("5.5","55.06"), ("5.25","52.55")]:
            assert client.post("/exchange-rates", json={"brl_per_usd": rate}).status_code == 201
            result = client.get(path).json()
            assert result["current_brl"] == equivalent
            assert result["current"] == first["current"] and not result["reasons"]
        assert len(client.get("/exchange-rates").json()) == 2
        client.patch("/products/1", json={"target_price":11})
        client.post("/collections/demo")
        alert = client.get("/alerts").json()[0]
        assert alert["currency"] == "USD" and "R$ 52,55" in alert["message"]
