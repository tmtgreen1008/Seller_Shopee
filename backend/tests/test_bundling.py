import io
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import pandas as pd
from app import bundling


def _orders():
    rows = []
    # 10 đơn: A+B mua cùng 6 lần, A một mình 2 lần, C một mình 2 lần
    for i in range(6):
        rows += [(f"O{i}", "A"), (f"O{i}", "B")]
    for i in range(6, 8):
        rows.append((f"O{i}", "A"))
    for i in range(8, 10):
        rows.append((f"O{i}", "C"))
    return pd.DataFrame(rows, columns=["Mã đơn hàng", "Tên sản phẩm"])


def test_transactions_grouped_by_order():
    tx = bundling.build_transactions(_orders())
    assert len(tx) == 10
    assert ["A", "B"] in tx


def test_rules_found_with_expected_metrics():
    res = bundling.mine_rules(bundling.build_transactions(_orders()), min_support=0.2)
    assert res["n_orders"] == 10 and res["n_multi_item_orders"] == 6
    r = next(x for x in res["rules"] if x["antecedents"] == ["B"] and x["consequents"] == ["A"])
    assert r["support"] == 0.6
    assert r["confidence"] == 1.0
    assert r["lift"] == round(1.0 / 0.8, 3)  # P(A)=0.8


def test_unknown_columns_raise():
    import pytest
    with pytest.raises(ValueError):
        bundling.build_transactions(pd.DataFrame({"x": [1], "y": [2]}))


def test_export_xlsx_roundtrip():
    res = bundling.mine_rules(bundling.build_transactions(_orders()), min_support=0.2)
    data = bundling.export_combos_xlsx(res["rules"], 0.05)
    df = pd.read_excel(io.BytesIO(data))
    assert len(df) == 1  # A+B chỉ xuất 1 lần dù có luật 2 chiều
    assert df.loc[0, "Số lượng SP"] == 2


def test_benchmark_both_algorithms_agree():
    tx = bundling.build_transactions(_orders())
    res = bundling.benchmark(tx, [0.5, 0.2], repeats=2)
    assert res["n_orders"] == 10 and res["n_items"] == 3
    assert len(res["rows"]) == 2
    assert all(r["same_result"] for r in res["rows"])
    assert res["rows"][0]["n_itemsets"] <= res["rows"][1]["n_itemsets"]
