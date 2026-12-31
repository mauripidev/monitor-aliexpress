from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app


def test_products(postgres):
    cfg = Config("alembic.ini")
    cfg.attributes["connection"] = postgres
    command.upgrade(cfg, "head")
    with TestClient(create_app(postgres.engine)) as client:
        def add(product, **kwargs):
            return client.post("/products", json=dict(product=product, **kwargs))

        for invalid in ("https://aliexpress.com.fake/item/1001.html",
                        "https://aliexpress.com@fake.com/item/1001.html", "abc"):
            assert add(invalid).status_code == 422
        assert add("404").status_code == 404
        assert add("503").status_code == 503
        assert add("1001", sku_id="fake").status_code == 422
        assert client.get("/products").json() == []
        result = add("https://pt.aliexpress.com/item/1001.html?x=1", sku_id="azul",
                     priority="alta", price_mode="total")
        assert result.status_code == 201
        item = result.json()
        assert item["sku_ids"] == ["azul"] and item["source"] == "demo"
        path = f"/products/{item['id']}"
        assert client.get(path).json() == item
        cycle = uuid4()
        postgres.execute(text("INSERT INTO collection_logs (cycle_id,status,attempts) "
                              "VALUES (:cycle,'ok',1)"), {"cycle": cycle})
        postgres.execute(text("INSERT INTO price_history "
                              "(product_id,country,currency,offer_type,cycle_id,sale_price) "
                              "VALUES (:id,'BR','USD','regular',:cycle,23)"),
                         {"id": item["id"], "cycle": cycle})
        postgres.commit()
        assert client.patch(path, json={"target_price": -1}).status_code == 422
        updated = client.patch(path, json={"target_price": "19.9901", "active": False}).json()
        assert updated["target_price"] == "19.9901" and updated["priority"] == "alta"
        duplicate = add("1001")
        assert duplicate.status_code == 200 and duplicate.json() == updated
        assert add("1001", sku_id="verde").status_code == 409
        assert client.get("/products?active=true").json() == []
        assert client.get("/products").json() == [updated]
        assert client.patch(path, json={"active": True}).json()["active"]
        assert len(client.get("/products?active=true").json()) == 1
        assert postgres.scalar(text("SELECT count(*) FROM price_history")) == 1
        assert add("2002").status_code == 201
        assert client.get("/products/999").status_code == 404
        assert client.get(path + "/analysis").status_code == 404
        client.patch(path, json={"price_mode": "item"})
        postgres.execute(text("""
            INSERT INTO price_history(product_id,variant_id,country,currency,offer_type,
                                      cycle_id,sale_price,available)
            SELECT product_id,id,'BR','USD','demo_sku',:cycle,179,true FROM product_variants
        """), {"cycle": cycle})
        postgres.commit()
        postgres.execute(text("INSERT INTO product_variants(product_id,sku_id) VALUES (:pid,'verde')"),
                         {"pid": item["id"]})
        postgres.execute(text("""
            INSERT INTO price_history(product_id,variant_id,country,currency,offer_type,
                                      cycle_id,sale_price,available)
            SELECT product_id,id,'BR','USD','demo_sku',:cycle,20,true
            FROM product_variants WHERE sku_id='verde'
        """), {"cycle": cycle})
        postgres.commit()
        response = client.get(path + "/analysis?sku_id=azul")
        assert response.status_code == 200
        assert response.json()["previous"] is None
        assert response.json()["current"] == "179.0000"
        assert client.get(path + "/analysis?sku_id=verde").json()["current"] == "20.0000"

