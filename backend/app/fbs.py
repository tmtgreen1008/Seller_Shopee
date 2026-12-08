"""Phân hệ 5: hỗ trợ nhà bán FBS (Fulfilled by Shopee).

Mô hình chi phí (mọi tham số do Admin cấu hình, xem FbsConfig):
- Phí xử lý đơn: theo bậc khối lượng; vượt bậc cuối thì cộng thêm mỗi 500g.
- Phí lưu kho: thể tích (m³) × đơn giá/m³/ngày × số ngày hàng nằm kho.
  Nếu gửi lượng hàng đủ bán D ngày với tốc độ đều, mỗi đơn vị nằm kho trung bình D/2 ngày.
- Phí lưu kho dài hạn: phần hàng còn nằm kho sau ngưỡng T ngày chịu thêm đơn giá dài hạn.
  Tỷ lệ đơn vị bị ảnh hưởng là (D−T)/D, mỗi đơn vị đó nằm quá ngưỡng trung bình (D−T)/2 ngày.
- Phí nhập kho: theo mỗi đơn vị gửi vào.
"""
import math
from dataclasses import dataclass, field

import pandas as pd

from .bundling import norm_text

Z_SCORE = {0.9: 1.2816, 0.95: 1.6449, 0.98: 2.0537, 0.99: 2.3263}


@dataclass
class FbsFees:
    tiers: list = field(default_factory=list)  # [{"max_weight_g": 500, "fee": 8000}, ...] tăng dần
    extra_per_500g: float = 0.0
    storage_per_m3_day: float = 0.0
    long_term_after_days: int = 90
    long_term_per_m3_day: float = 0.0
    inbound_per_unit: float = 0.0


def volume_m3(length_cm: float, width_cm: float, height_cm: float) -> float:
    return max(length_cm, 0) * max(width_cm, 0) * max(height_cm, 0) / 1_000_000


def fulfillment_fee(weight_g: float, fees: FbsFees) -> float:
    tiers = sorted(fees.tiers, key=lambda t: t["max_weight_g"])
    if not tiers:
        return 0.0
    for t in tiers:
        if weight_g <= t["max_weight_g"]:
            return float(t["fee"])
    over = weight_g - tiers[-1]["max_weight_g"]
    return float(tiers[-1]["fee"]) + math.ceil(over / 500) * fees.extra_per_500g


def storage_per_unit(vol_m3: float, cover_days: float, fees: FbsFees) -> dict:
    d = max(cover_days, 0)
    base = vol_m3 * fees.storage_per_m3_day * d / 2
    t = fees.long_term_after_days
    long_term = 0.0
    if d > t > 0:
        long_term = vol_m3 * fees.long_term_per_m3_day * ((d - t) / d) * ((d - t) / 2)
    return {"storage": base, "long_term": long_term}


def fbs_cost_per_unit(weight_g: float, vol_m3: float, cover_days: float, fees: FbsFees) -> dict:
    s = storage_per_unit(vol_m3, cover_days, fees)
    parts = {
        "fulfillment": fulfillment_fee(weight_g, fees),
        "storage": s["storage"],
        "long_term": s["long_term"],
        "inbound": fees.inbound_per_unit,
    }
    parts["total"] = sum(parts.values())
    return {k: round(v, 2) for k, v in parts.items()}


def compare(price: float, platform_fee_rate: float, platform_fixed_fee: float, cost: float,
            weight_g: float, vol_m3: float, daily_sales: float, cover_days: float,
            self_ship_cost: float, self_pack_cost: float, fbs_ship_cost: float,
            fbs_uplift: float, fees: FbsFees) -> dict:
    """So sánh lợi nhuận mỗi đơn và mỗi tháng giữa tự giao và FBS.

    platform_fee_rate / platform_fixed_fee: phí sàn chung (phí cố định %, thanh toán %, Xtra %, phí hạ tầng).
    self_ship_cost / fbs_ship_cost: phần phí vận chuyển shop chịu trong từng cách.
    fbs_uplift: tỷ lệ tăng đơn kỳ vọng khi dùng FBS (0.1 = +10%), do người bán ước lượng.
    """
    platform = price * platform_fee_rate + platform_fixed_fee
    fbs = fbs_cost_per_unit(weight_g, vol_m3, cover_days, fees)

    self_cost = platform + cost + self_ship_cost + self_pack_cost
    fbs_cost = platform + cost + fbs_ship_cost + fbs["total"]
    self_profit = price - self_cost
    fbs_profit = price - fbs_cost
    self_orders = daily_sales * 30
    fbs_orders = daily_sales * (1 + fbs_uplift) * 30

    def mode(profit, orders, breakdown):
        return {"profit_per_order": round(profit), "margin": round(profit / price, 4) if price else 0,
                "orders_per_month": round(orders, 1), "profit_per_month": round(profit * orders),
                "breakdown": {k: round(v) for k, v in breakdown.items()}}

    self_m = mode(self_profit, self_orders, {"platform": platform, "cost": cost,
                                             "shipping": self_ship_cost, "packing": self_pack_cost})
    fbs_m = mode(fbs_profit, fbs_orders, {"platform": platform, "cost": cost, "shipping": fbs_ship_cost,
                                          "fulfillment": fbs["fulfillment"], "storage": fbs["storage"],
                                          "long_term": fbs["long_term"], "inbound": fbs["inbound"]})
    diff = fbs_m["profit_per_month"] - self_m["profit_per_month"]
    # Mức tăng đơn tối thiểu để FBS hòa với tự giao (nếu FBS lỗ/đơn thì không bao giờ hòa)
    # Tự giao lỗ/hòa mà FBS có lãi thì FBS thắng ngay cả khi không tăng đơn: cần 0%.
    breakeven_uplift = None
    if fbs_profit > 0 and self_orders > 0:
        breakeven_uplift = round(max(0.0, self_profit * self_orders / (fbs_profit * daily_sales * 30) - 1), 6)
    return {"self": self_m, "fbs": fbs_m, "monthly_difference": round(diff),
            "better": "fbs" if diff > 0 else "self" if diff < 0 else "equal",
            "breakeven_uplift": breakeven_uplift}


# ---------------- Kế hoạch gửi hàng vào kho ----------------
DATE_COLS = ["ngày đặt hàng", "thời gian đặt hàng", "order date", "create_time", "ngày"]
QTY_COLS = ["số lượng", "quantity", "qty"]


def _find(df: pd.DataFrame, names: list[str]) -> str | None:
    low = {norm_text(c).lower(): c for c in df.columns}
    return next((low[n] for n in names if n in low), None)


def parse_dates(col: pd.Series) -> pd.Series:
    """Đọc ngày: ưu tiên dạng ISO (2026-11-02), còn lại theo kiểu Việt Nam ngày/tháng/năm (02/11/2026)."""
    raw = col.astype(str).str.strip()
    iso = pd.to_datetime(raw, errors="coerce", format="ISO8601")
    # format="mixed": mỗi ô tự nhận dạng riêng, file trộn "02/11/2026" và "02-11-2026 14:30" không bị mất dòng
    vn = pd.to_datetime(raw.where(iso.isna()), errors="coerce", dayfirst=True, format="mixed")
    return iso.fillna(vn).dt.normalize()


def daily_sales(df: pd.DataFrame, item_col: str) -> tuple[pd.DataFrame, int]:
    """Bảng số lượng bán theo ngày × SKU (điền 0 cho ngày không bán) và số ngày quan sát."""
    date_col = _find(df, DATE_COLS)
    if not date_col:
        raise ValueError("File cần có cột ngày đặt hàng (ví dụ 'Ngày đặt hàng') để tính tốc độ bán.")
    qty_col = _find(df, QTY_COLS)
    d = pd.DataFrame({
        "date": parse_dates(df[date_col]),
        "sku": df[item_col].astype(str).map(norm_text),
        "qty": pd.to_numeric(df[qty_col], errors="coerce").fillna(1) if qty_col else 1,
    }).dropna(subset=["date"])
    if d.empty:
        raise ValueError("Không đọc được ngày đặt hàng nào hợp lệ.")
    days = pd.date_range(d["date"].min(), d["date"].max(), freq="D")
    table = d.pivot_table(index="date", columns="sku", values="qty", aggfunc="sum").reindex(days, fill_value=0).fillna(0)
    return table, len(days)


def plan_inventory(table: pd.DataFrame, lead_time_days: float, cover_days: float, service_level: float,
                   stock: dict | None = None, products: dict | None = None,
                   fees: FbsFees | None = None) -> list[dict]:
    """Đề xuất số lượng gửi kho cho từng SKU.

    Tồn kho an toàn = z × σ_ngày × √(thời gian nhập kho)
    Điểm đặt hàng lại = nhu cầu trung bình × thời gian nhập kho + tồn kho an toàn
    Lượng nên gửi (chỉ khi tồn hiện có ≤ điểm đặt hàng lại)
        = nhu cầu trung bình × (thời gian nhập kho + số ngày muốn đủ bán) + tồn kho an toàn − tồn hiện có
    (hàng vẫn bán ra trong lúc lô mới đang trên đường vào kho, nên phải bù phần đó
    để khi về kho còn đủ bán `cover_days` ngày)
    """
    z = Z_SCORE.get(service_level, 1.6449)
    stock = stock or {}
    products = products or {}
    rows = []
    for sku in table.columns:
        s = table[sku]
        avg, sd = float(s.mean()), float(s.std(ddof=0))
        safety = z * sd * math.sqrt(max(lead_time_days, 0))
        rop = avg * lead_time_days + safety
        on_hand = float(stock.get(sku, 0))
        need_now = avg > 0 and on_hand <= rop
        send = max(0.0, avg * (lead_time_days + cover_days) + safety - on_hand) if need_now else 0.0
        days_left = on_hand / avg if avg > 0 else None
        # Số ngày đủ bán tính từ lúc lô mới về kho (đã trừ phần bán trong thời gian nhập kho)
        target_days = max(0.0, on_hand + send - avg * lead_time_days) / avg if avg > 0 else None

        status = "ok"
        if avg == 0:
            status = "no_sales"
        elif need_now:
            status = "reorder"
        if fees and target_days is not None and target_days > fees.long_term_after_days:
            status = "long_term_risk"

        row = {"sku": sku, "avg_daily": round(avg, 2), "std_daily": round(sd, 2), "total_sold": int(s.sum()),
               "safety_stock": math.ceil(safety), "reorder_point": math.ceil(rop), "on_hand": on_hand,
               "send_qty": math.ceil(send), "days_of_stock_now": None if days_left is None else round(days_left, 1),
               "days_of_stock_after": None if target_days is None else round(target_days, 1),
               "status": status, "storage_cost_month": None}
        p = products.get(sku)
        if p and fees and avg > 0:
            vol = volume_m3(p["length_cm"], p["width_cm"], p["height_cm"])
            units_avg = (max(0.0, on_hand - avg * lead_time_days) + send) / 2  # tồn bình quân sau khi lô mới về
            row["storage_cost_month"] = round(units_avg * vol * fees.storage_per_m3_day * 30)
        rows.append(row)
    order = {"long_term_risk": 0, "reorder": 1, "ok": 2, "no_sales": 3}
    return sorted(rows, key=lambda r: (order[r["status"]], -r["avg_daily"]))
