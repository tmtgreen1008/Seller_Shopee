import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import pandas as pd
import pytest
from app import fbs

FEES = fbs.FbsFees(
    tiers=[{"max_weight_g": 200, "fee": 6000}, {"max_weight_g": 500, "fee": 8000}, {"max_weight_g": 1000, "fee": 10000}],
    extra_per_500g=2000, storage_per_m3_day=5000, long_term_after_days=90, long_term_per_m3_day=15000,
    inbound_per_unit=500)


def test_volume():
    assert fbs.volume_m3(20, 10, 5) == pytest.approx(0.001)


@pytest.mark.parametrize("w,fee", [(150, 6000), (200, 6000), (201, 8000), (1000, 10000), (1001, 12000), (1500, 12000), (1501, 14000)])
def test_fulfillment_tiers(w, fee):
    assert fbs.fulfillment_fee(w, FEES) == fee


def test_storage_average_half_cover():
    # 0.001 m³ × 5000đ × 30/2 ngày = 75đ
    s = fbs.storage_per_unit(0.001, 30, FEES)
    assert s["storage"] == pytest.approx(75) and s["long_term"] == 0


def test_long_term_only_beyond_threshold():
    # D=120, T=90: tỷ lệ (30/120) × (30/2) ngày × 0.001 × 15000 = 56.25
    s = fbs.storage_per_unit(0.001, 120, FEES)
    assert s["long_term"] == pytest.approx(56.25)


def test_cost_per_unit_sums_parts():
    c = fbs.fbs_cost_per_unit(300, 0.001, 30, FEES)
    assert c["total"] == pytest.approx(8000 + 75 + 0 + 500)


def test_compare_uplift_and_breakeven():
    args = dict(price=100000, platform_fee_rate=0.2, platform_fixed_fee=3000, cost=50000, weight_g=300,
                vol_m3=0.001, daily_sales=10, cover_days=30, self_ship_cost=0, self_pack_cost=12000,
                fbs_ship_cost=0, fees=FEES)
    no = fbs.compare(fbs_uplift=0, **args)
    # tự giao: 100000-23000-50000-12000 = 15000; FBS: 100000-23000-50000-8575 = 18425
    assert no["self"]["profit_per_order"] == 15000 and no["fbs"]["profit_per_order"] == 18425
    assert no["better"] == "fbs"
    more = fbs.compare(fbs_uplift=0.2, **args)
    assert more["fbs"]["orders_per_month"] == pytest.approx(360)
    assert more["monthly_difference"] > no["monthly_difference"]
    # Ở mức tăng đơn hòa vốn, lợi nhuận tháng hai cách bằng nhau
    be = fbs.compare(fbs_uplift=0, **{**args, "self_pack_cost": 2000})["breakeven_uplift"]
    eq = fbs.compare(fbs_uplift=be, **{**args, "self_pack_cost": 2000})
    assert abs(eq["monthly_difference"]) < 50


def _orders():
    rows = []
    for day in range(1, 11):  # 10 ngày
        rows.append({"Ngày đặt hàng": f"2026-11-{day:02d}", "Tên sản phẩm": "A", "Số lượng": 2})
        if day % 2 == 0:
            rows.append({"Ngày đặt hàng": f"2026-11-{day:02d}", "Tên sản phẩm": "B", "Số lượng": 1})
    return pd.DataFrame(rows)


def test_daily_sales_fills_zero_days():
    table, n = fbs.daily_sales(_orders(), "Tên sản phẩm")
    assert n == 10
    assert table["A"].sum() == 20 and table["B"].sum() == 5 and (table["B"] == 0).sum() == 5


def test_daily_sales_needs_date_column():
    with pytest.raises(ValueError):
        fbs.daily_sales(pd.DataFrame({"Tên sản phẩm": ["A"]}), "Tên sản phẩm")


def test_plan_formulas():
    table, _ = fbs.daily_sales(_orders(), "Tên sản phẩm")
    rows = {r["sku"]: r for r in fbs.plan_inventory(table, lead_time_days=4, cover_days=30, service_level=0.95,
                                                    stock={"A": 100}, fees=FEES)}
    a, b = rows["A"], rows["B"]
    # A bán đều 2/ngày: σ=0, không cần tồn an toàn; cần 60 cho 30 ngày, đã có 100 -> không gửi thêm
    assert a["avg_daily"] == 2 and a["safety_stock"] == 0 and a["send_qty"] == 0 and a["days_of_stock_now"] == 50
    assert a["status"] == "ok"
    # B: trung bình 0.5, σ=0.5, z=1.6449, L=4 -> an toàn = 1.6449*0.5*2 = 1.64 -> 2
    # gửi = 0.5*(4 ngày chờ + 30 ngày đủ bán) + 1.64 = 18.64 -> 19
    assert b["safety_stock"] == 2 and b["send_qty"] == 19 and b["status"] == "reorder"


def test_plan_flags_long_term_risk():
    table, _ = fbs.daily_sales(_orders(), "Tên sản phẩm")
    rows = {r["sku"]: r for r in fbs.plan_inventory(table, 4, 30, 0.95, stock={"A": 400}, fees=FEES)}
    assert rows["A"]["status"] == "long_term_risk"  # 400/2 = 200 ngày > 90


def test_parse_dates_iso_and_vietnamese():
    s = fbs.parse_dates(pd.Series(["2026-11-02", "02/11/2026 10:30", "2026-11-02 08:15:00", "xyz"]))
    assert list(s[:3].dt.strftime("%Y-%m-%d")) == ["2026-11-02"] * 3 and pd.isna(s[3])
