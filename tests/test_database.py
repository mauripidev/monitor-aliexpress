from decimal import Decimal
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config


def test_schema(postgres):
    db = postgres
    cfg = Config("alembic.ini")
    cfg.attributes["connection"] = db
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    assert set(sa.inspect(db).get_table_names()) == {"alembic_version"}
    db.commit()
    command.upgrade(cfg, "head")
    meta = sa.MetaData()
    meta.reflect(db)
    products = meta.tables["products"]
    history = meta.tables["price_history"]

    def rejected(statement):
        with pytest.raises(sa.exc.IntegrityError), db.begin_nested():
            db.execute(statement)

    db.execute(products.insert(), [{"external_id": "1"}, {"external_id": "2"}])
    rejected(products.insert().values(external_id="1"))
    db.execute(meta.tables["product_variants"].insert().values(product_id=1, sku_id="a"))
    cycles = [uuid4(), uuid4()]
    for cycle in cycles:
        db.execute(meta.tables["collection_logs"].insert().values(
            cycle_id=cycle, status="ok", attempts=1))
    price = Decimal("12345678901234.5678")
    row = history.insert().values(product_id=1, country="BR", currency="BRL",
                                  offer_type="regular", sale_price=price, cycle_id=cycles[0])
    db.execute(row)
    observed = db.execute(history.select()).one()
    assert observed.sale_price == price
    assert observed.shipping_price is observed.total_price is observed.variant_id is None
    rejected(row)
    db.execute(row.values(cycle_id=cycles[1]))
    db.execute(row.values(variant_id=1))
    rejected(row.values(variant_id=1))
    rejected(row.values(product_id=2, variant_id=1))

