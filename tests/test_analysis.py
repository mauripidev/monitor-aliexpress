from datetime import UTC, datetime, timedelta
from decimal import Decimal as D
from uuid import uuid4

import pytest

from app.services.deal_detector import Rules, classify
from app.services.price_analyzer import analyze

NOW = datetime(2026, 12, 31, 15, tzinfo=UTC)


def point(days, price, hours=0):
    return dict(collected_at=NOW - timedelta(days=days, hours=hours), cycle_id=uuid4(),
                available=True, sale_price=D(price), total_price=None)


def history(days=7):
    return [point(i, 245) for i in range(days, 0, -1)]


@pytest.mark.parametrize("price,pct,label", [
    (250, "-2.04", "Acima do habitual"), (179, "26.94", "Ótima oferta")
])
def test_reference(price, pct, label):
    result = analyze(history() + [point(0, price)])
    assert result["reference"] == 245
    assert result["discount_pct"] == D(pct)
    assert result["classification"] == label
    assert result["status"] == "preliminary"
    assert result["change_24h_pct"] == -D(pct)


@pytest.mark.parametrize("pct,label", [
    (0, "Normal"), (5, "Pequena queda"), (10, "Boa oferta"),
    (20, "Ótima oferta"), (30, "Excelente oferta")
])
def test_bounds(pct, label):
    assert classify(D(pct)) == label


def test_coverage_and_target():
    rows = history(6) + [point(0, 179)]
    assert analyze(rows, target=180)["reasons"] == ["target"]
    assert analyze(rows)["reference"] is None
    assert analyze(rows, "total")["status"] == "no_price"
    rows[-1]["available"] = False
    assert analyze(rows, target=180)["reasons"] == []
    assert analyze(history(30) + [point(0, 245)])["status"] == "complete"


def test_daily_weight_timezone_and_spike():
    # 02:00 UTC is still yesterday in São Paulo.
    rows = history(7)[:-1] + [point(0, 300, 13) for _ in range(50)]
    rows += [point(0, 400, 12), point(0, 179)]
    r = analyze(rows)
    assert r["windows"]["30"]["days"] == 7
    assert r["reference"] == 245 and r["recent_spike"]
    assert r["windows"]["7"]["mean"] == D(1770) / 7
    assert r["previous"] == 400 and r["maximum"] == 400
    assert r["reasons"] == ["new_low", "drop"]
    assert not analyze(rows, rules=Rules(spike=D(80)))["recent_spike"]


def test_confirmation_and_prior_promotion():
    rows = history(10) + [point(0, 179, 4), point(0, 100, 2)]
    first = analyze(rows, target=120)
    assert first["confirmation"] == "pending" and first["reasons"] == []
    assert first["seconds_since_promotion"] == 7200
    second = analyze(rows + [point(0, 100)], target=120)
    assert second["confirmation"] == "confirmed"
    assert "drop" in second["reasons"]
    assert analyze(rows, rules=Rules(extreme=D(70)))["confirmation"] == "not_required"


def test_invalid_and_old_observations():
    rows = [point(31, 245), point(10, 0), point(9, "NaN")] + history(6) + [point(0, 180)]
    result = analyze(rows)
    assert result["windows"]["30"]["days"] == 6
    assert result["windows"]["90"]["days"] == 7
    assert result["minimum"] == 180
