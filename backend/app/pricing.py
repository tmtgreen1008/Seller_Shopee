"""Logic định giá thuần (không phụ thuộc DB) để dễ kiểm thử.

Quy ước: các tỷ lệ là số thập phân (0.08 = 8%), tiền là VND.
"""
from dataclasses import dataclass


@dataclass
class FeeConfig:
    commission_rate: float = 0.0   # phí cố định theo ngành hàng
    payment_rate: float = 0.0      # phí thanh toán
    service_rate: float = 0.0      # Freeship Xtra, Voucher Xtra...
    fixed_fee: float = 0.0         # phí hạ tầng / đơn

    @property
    def total_rate(self) -> float:
        return self.commission_rate + self.payment_rate + self.service_rate


def _check_denominator(d: float) -> None:
    if d <= 0:
        raise ValueError("Tổng phí + voucher + biên lợi nhuận >= 100%, không thể định giá")


def breakeven_price(cost: float, shipping: float, fees: FeeConfig, voucher_rate: float = 0.0,
                    extra: float = 0.0) -> float:
    """extra: chi phí cố định khác mỗi đơn (ví dụ phí FBS)."""
    d = 1 - fees.total_rate - voucher_rate
    _check_denominator(d)
    return (cost + shipping + fees.fixed_fee + extra) / d


def target_price(cost: float, shipping: float, fees: FeeConfig, margin: float, voucher_rate: float = 0.0,
                 extra: float = 0.0) -> float:
    """Giá bán để đạt biên lợi nhuận `margin` tính trên giá bán."""
    d = 1 - fees.total_rate - voucher_rate - margin
    _check_denominator(d)
    return (cost + shipping + fees.fixed_fee + extra) / d


def simulate(price: float, cost: float, shipping: float, fees: FeeConfig,
             voucher_rate: float = 0.0, return_rate: float = 0.0,
             return_cost: float = 0.0, target_margin: float = 0.1, extra: float = 0.0) -> dict:
    fee_amount = price * fees.total_rate + fees.fixed_fee
    voucher_amount = price * voucher_rate
    profit = price - fee_amount - voucher_amount - cost - shipping - extra
    margin = profit / price if price > 0 else 0.0
    expected_profit = (1 - return_rate) * profit - return_rate * return_cost
    expected_margin = expected_profit / price if price > 0 else 0.0

    if expected_margin < 0:
        status = "red"
    elif expected_margin < target_margin - 1e-9:  # dung sai số thực
        status = "yellow"
    else:
        status = "green"

    return {
        "price": round(price),
        "breakdown": {
            "commission": round(price * fees.commission_rate),
            "payment": round(price * fees.payment_rate),
            "service": round(price * fees.service_rate),
            "fixed_fee": round(fees.fixed_fee),
            "voucher": round(voucher_amount),
            "cost": round(cost),
            "shipping": round(shipping),
            "fbs": round(extra),
        },
        "profit_per_order": round(profit),
        "margin": round(margin, 4),
        "expected_profit": round(expected_profit),
        "expected_margin": round(expected_margin, 4),
        "status": status,
    }
