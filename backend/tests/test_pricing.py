import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import pytest
from app.pricing import FeeConfig, breakeven_price, target_price, simulate

FEES = FeeConfig(commission_rate=0.08, payment_rate=0.05, service_rate=0.06, fixed_fee=3000)


def test_breakeven_gives_zero_profit():
    p = breakeven_price(cost=50000, shipping=5000, fees=FEES)
    # (50000+5000+3000)/(1-0.19) = 71604.9
    assert round(p) == 71605
    assert abs(simulate(p, 50000, 5000, FEES)["profit_per_order"]) <= 1


def test_target_price_hits_margin():
    p = target_price(50000, 5000, FEES, margin=0.1)
    assert simulate(p, 50000, 5000, FEES)["margin"] == pytest.approx(0.1, abs=1e-3)


def test_status_colors():
    be = breakeven_price(50000, 5000, FEES)
    assert simulate(be * 0.9, 50000, 5000, FEES)["status"] == "red"
    assert simulate(be * 1.02, 50000, 5000, FEES)["status"] == "yellow"
    assert simulate(be * 1.5, 50000, 5000, FEES)["status"] == "green"


def test_return_rate_lowers_expected_profit():
    base = simulate(100000, 50000, 5000, FEES)
    ret = simulate(100000, 50000, 5000, FEES, return_rate=0.1, return_cost=20000)
    assert ret["expected_profit"] < base["expected_profit"]


def test_impossible_pricing_raises():
    with pytest.raises(ValueError):
        target_price(1000, 0, FEES, margin=0.9)


def test_target_price_is_green_not_yellow():
    """Giá đề xuất đạt đúng biên mục tiêu phải là Xanh dù có sai số số thực."""
    fees = FeeConfig(0.08, 0.05, 0.09, 3000)
    for margin in (0.05, 0.1, 0.15, 0.2):
        p = target_price(50000, 5000, fees, margin)
        assert simulate(p, 50000, 5000, fees, target_margin=margin)["status"] == "green"
