import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert


class Products:
    def __init__(self, engine):
        self.engine = engine
        meta = sa.MetaData()
        self.products = sa.Table("products", meta, autoload_with=engine)
        self.variants = sa.Table("product_variants", meta, autoload_with=engine)

    def query(self):
        p, v = self.products, self.variants
        skus = (sa.select(sa.func.array_agg(v.c.sku_id))
                .where(v.c.product_id == p.c.id, v.c.active).scalar_subquery())
        return sa.select(p, skus.label("sku_ids"))

    def find(self, **filters):
        with self.engine.connect() as db:
            return db.execute(self.query().filter_by(**filters)).mappings().one_or_none()

    def list(self, active):
        query = self.query().order_by(self.products.c.id)
        if active is not None:
            query = query.filter_by(active=active)
        with self.engine.connect() as db:
            return db.execute(query).mappings().all()

    def create(self, values, sku_id):
        p = self.products
        stmt = (insert(p).values(**values).on_conflict_do_nothing(index_elements=["external_id"])
                .returning(p.c.id))
        with self.engine.begin() as db:
            pid = db.scalar(stmt)
            if pid is not None and sku_id:
                db.execute(self.variants.insert().values(product_id=pid, sku_id=sku_id))
            row = db.execute(self.query().filter_by(external_id=values["external_id"])).mappings().one()
            return row, pid is not None

    def update(self, pid, changes):
        with self.engine.begin() as db:
            db.execute(self.products.update().where(self.products.c.id == pid).values(**changes))
            return db.execute(self.query().filter_by(id=pid)).mappings().one_or_none()
