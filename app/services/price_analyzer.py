from collections import defaultdict
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP
from statistics import mean, median
from zoneinfo import ZoneInfo

from app.services.deal_detector import Rules, classify, discount

LOCAL = ZoneInfo("America/Sao_Paulo")
DAY = timedelta(days=1)


def rounded(value):
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def analyze(rows, mode="item", target=None, rules=None):
    """One comparable series, ordered by timestamp and id, oldest first."""
    rules = rules or Rules.from_env()
    field = {"item": "sale_price", "total": "total_price"}[mode]
    latest = rows[-1]
    now = latest["collected_at"]

    def valid(row):
        price = row[field]
        return (row["available"] is True and price is not None
                and price.is_finite() and price > 0)

    result = dict(as_of=now, cycle_id=latest["cycle_id"], mode=mode,
                  available=latest["available"], target_price=target, reasons=[],
                  unknown_costs=[k for k in ("shipping_price", "tax_amount")
                                 if latest.get(k) is None])
    if not valid(latest):
        return dict(result, status="no_price", current=None)

    current = latest[field]
    today = now.astimezone(LOCAL).date()
    prior = [row for row in rows[:-1] if valid(row)]
    prices = [row[field] for row in prior]
    daily = defaultdict(list)
    for row in prior:
        daily[row["collected_at"].astimezone(LOCAL).date()].append(row[field])
    medians = {day: median(values) for day, values in daily.items()}

    def window(day, size):
        return [medians[d] for n in range(1, size + 1) if (d := day - n * DAY) in medians]

    stats = {}
    for size in (7, 30, 90):
        values = window(today, size)
        stats[str(size)] = dict(days=len(values), mean=mean(values) if values else None,
                                median=median(values) if values else None)
    days = stats["30"]["days"]
    reference = stats["30"]["median"] if days >= 7 else None
    previous_min = min(prices, default=None)
    baseline = next((r[field] for r in reversed(prior) if r["collected_at"] <= now - DAY), None)
    result.update(current=current, previous=prices[-1] if prices else None,
                  minimum=min([current, *prices]), maximum=max([current, *prices]),
                  previous_min=previous_min, windows=stats, reference=reference,
                  change_24h_pct=rounded(-discount(baseline, current)) if baseline else None,
                  status="insufficient" if days < 7 else "preliminary" if days < 30 else "complete",
                  classification=None, discount_pct=None, confirmation="not_required",
                  recent_spike=False, seconds_since_promotion=None)
    reasons = result["reasons"]
    if target is not None and current <= target:
        reasons.append("target")
    if reference is None:
        return result

    pct = discount(reference, current)
    result.update(discount_pct=rounded(pct), savings=reference-current,
                  classification=classify(pct))
    if pct >= rules.extreme:
        prev = rows[-2]
        confirmed = (valid(prev) and prev["cycle_id"] != latest["cycle_id"]
                     and prev["collected_at"] < now and prev[field] == current)
        result["confirmation"] = "confirmed" if confirmed else "pending"
        if not confirmed:
            reasons.clear()
    if pct >= rules.promotion:
        result["recent_spike"] = any(
            r["collected_at"] >= now - 3 * DAY and -discount(reference, r[field]) >= rules.spike
            for r in prior)
    if result["confirmation"] != "pending":
        if current < previous_min:
            reasons.append("new_low")
        if pct >= rules.promotion:
            reasons.append("drop")

    # Reconstruct earlier promotions against their own preceding calendar days.
    refs = {}
    for i in range(len(rows) - 2, -1, -1):
        row = rows[i]
        if not valid(row):
            continue
        day = row["collected_at"].astimezone(LOCAL).date()
        if day not in refs:
            values = window(day, 30)
            refs[day] = median(values) if len(values) >= 7 else None
        if refs[day] is None:
            continue
        past = discount(refs[day], row[field])
        if past < rules.promotion:
            continue
        if past >= rules.extreme and not (
            i and valid(rows[i-1]) and rows[i-1][field] == row[field]
            and rows[i-1]["cycle_id"] != row["cycle_id"]
            and rows[i-1]["collected_at"] < row["collected_at"]
        ):
            continue
        result["seconds_since_promotion"] = int((now - row["collected_at"]).total_seconds())
        break
    return result
