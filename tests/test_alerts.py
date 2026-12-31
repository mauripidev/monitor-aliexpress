from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app
from app.services.notifications import prepare, deliver, process


def test_alerts(postgres):
    db = postgres
    engine = db.engine
    cfg = Config("alembic.ini")
    cfg.attributes["connection"] = db
    command.upgrade(cfg, "head")
    db.execute(text("""
        INSERT INTO products(external_id,title,target_price,source)
        VALUES ('1','Monitor',200,'demo')
    """))

    def observe(price, days=0):
        cycle = uuid4()
        db.execute(text("INSERT INTO collection_logs(cycle_id,status,attempts) VALUES (:c,'ok',1)"),
                   {"c": cycle})
        db.execute(text("""
            INSERT INTO price_history(product_id,country,currency,offer_type,sale_price,
                                      available,cycle_id,collected_at)
            VALUES (1,'BR','USD','demo_listing',:price,:stock,:c,
                    clock_timestamp()-:days * interval '1 day')
        """), dict(price=price, stock=price is not None, c=cycle, days=days))
        db.commit()

    def fail(message):
        raise TimeoutError("secret")

    observe(180)
    prepare(engine)
    deliver(engine, fail)
    assert db.scalar(text("SELECT status FROM alerts")) == "retry"
    db.execute(text("UPDATE alerts SET retry_at=now()"))
    db.commit()
    engine.dispose()
    process(engine)
    observe(170)
    process(engine)
    with TestClient(create_app(engine)) as client:
        items = client.post("/alerts/simulate").json()
        assert len(items) == 1
        alert = items[0]
        assert alert["attempts"] == 2 and alert["status"] == "simulated"
        assert alert["alert_type"] == "target"
        assert "Monitor" in alert["message"] and "US$ 180,00" in alert["message"]
        assert "frete" in alert["message"] and "secret" not in alert["message"]
        for price in (220, 180, None, 230):
            observe(price)
            process(engine)
        assert len(client.get("/alerts").json()) == 2
        observe(230)
        process(engine)
        assert client.get("/alerts").json()[0]["alert_type"] == "restock"
        for day in range(7, 0, -1):
            observe(245, day)
        observe(160)
        process(engine)
        alerts = client.get("/alerts").json()
        assert len(alerts) == 4
        assert alerts[0]["alert_type"] == "target,new_low,drop"
        assert "7/30" in alerts[0]["message"]
        assert client.get("/alerts/daily").json()["total"] == 4
        observe(245)
        process(engine)
        observe(155)
        prepare(engine)
        for _ in range(3):
            db.execute(text("UPDATE alerts SET retry_at=now() WHERE status='retry'"))
            db.commit()
            deliver(engine, fail)
        process(engine)
        last = client.get("/alerts").json()[0]
        assert last["status"] == "failed" and last["attempts"] == 3


def test_telegram_configuration(monkeypatch):
    import pytest
    from app.notifications.telegram import telegram_request

    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    with pytest.raises(ValueError):
        telegram_request("teste")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "mock")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "local")
    url, payload = telegram_request("teste")
    assert url.endswith("/botmock/sendMessage")
    assert payload == {"chat_id": "local", "text": "teste"}
