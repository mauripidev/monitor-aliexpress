from sqlalchemy import text


def begin_cycle(db, cycle):
    if not db.scalar(text("SELECT pg_try_advisory_xact_lock(731104)")):
        return "busy"
    return db.scalar(text("SELECT status FROM collection_logs WHERE cycle_id=:id"),
                     {"id": cycle})


def targets(db, priorities):
    return db.execute(text("""
        SELECT p.id AS product_id, p.external_id, v.id AS variant_id, v.sku_id
        FROM products p LEFT JOIN product_variants v ON v.product_id=p.id
        WHERE p.active AND p.source='demo' AND (v.id IS NULL OR v.active)
          AND p.priority = ANY(:priorities)
        ORDER BY p.id, v.id
    """), {"priorities": list(priorities)}).mappings().all()


def save(db, cycle, rows, attempts, errors, duration):
    status = "ok" if not errors else ("partial" if rows else "failed")
    db.execute(text("""
        INSERT INTO collection_logs(cycle_id,status,attempts,sanitized_error,duration_ms)
        VALUES (:cycle,:status,:attempts,:error,:duration)
    """), dict(cycle=cycle, status=status, attempts=attempts, duration=duration,
               error=", ".join(f"{k}={v}" for k, v in errors.items()) or None))
    if rows:
        db.execute(text("""
            INSERT INTO price_history(product_id,variant_id,country,currency,offer_type,
                                      sale_price,available,cycle_id,collected_at)
            SELECT :product_id,:variant_id,'BR','USD',:offer,:price,:available,:cycle,clock_timestamp()
            FROM products WHERE id=:product_id AND active AND source='demo'
        """), [dict(row, cycle=cycle) for row in rows])
    return status
