"""Phân hệ 4: khai phá luật kết hợp (FP-Growth) và xuất Excel combo."""
import io
import statistics
import time

import pandas as pd
from mlxtend.frequent_patterns import apriori, association_rules, fpgrowth
from mlxtend.preprocessing import TransactionEncoder

# Tên cột có thể gặp trong file đơn hàng xuất từ Shopee (so khớp không phân biệt hoa thường)
ORDER_COLS = ["mã đơn hàng", "order id", "order_id", "order_sn"]
ITEM_COLS = ["tên sản phẩm", "sku sản phẩm", "tên sản phẩm/sku", "product name", "item", "sku"]


def _find_col(df: pd.DataFrame, candidates: list[str]) -> str | None:
    lowered = {str(c).strip().lower(): c for c in df.columns}
    for name in candidates:
        if name in lowered:
            return lowered[name]
    return None


def read_orders(content: bytes, filename: str) -> pd.DataFrame:
    buf = io.BytesIO(content)
    if filename.lower().endswith((".xlsx", ".xlsm")):
        return pd.read_excel(buf)
    return pd.read_csv(buf)


def build_transactions(df: pd.DataFrame, order_col: str | None = None,
                       item_col: str | None = None) -> list[list[str]]:
    order_col = order_col or _find_col(df, ORDER_COLS)
    item_col = item_col or _find_col(df, ITEM_COLS)
    if not order_col or not item_col:
        raise ValueError(
            f"Không nhận diện được cột mã đơn / sản phẩm. Các cột hiện có: {list(df.columns)}")
    d = df[[order_col, item_col]].dropna().astype(str)
    d[item_col] = d[item_col].str.strip()
    return [sorted(set(items)) for items in d.groupby(order_col)[item_col].apply(list)]


def mine_rules(transactions: list[list[str]], min_support: float = 0.02,
               min_confidence: float = 0.3, min_lift: float = 1.0) -> dict:
    multi = [t for t in transactions if len(t) >= 2]
    if len(transactions) < 2 or not multi:
        return {"n_orders": len(transactions), "n_multi_item_orders": len(multi),
                "runtime_ms": 0, "rules": []}

    te = TransactionEncoder()
    onehot = pd.DataFrame(te.fit(transactions).transform(transactions), columns=te.columns_)

    t0 = time.perf_counter()
    freq = fpgrowth(onehot, min_support=min_support, use_colnames=True)
    runtime_ms = round((time.perf_counter() - t0) * 1000, 2)

    rules = []
    if len(freq) and (freq["itemsets"].map(len) >= 2).any():
        rdf = association_rules(freq, metric="confidence", min_threshold=min_confidence)
        rdf = rdf[rdf["lift"] >= min_lift].sort_values(["lift", "confidence"], ascending=False)
        for _, r in rdf.iterrows():
            rules.append({
                "antecedents": sorted(r["antecedents"]),
                "consequents": sorted(r["consequents"]),
                "support": round(float(r["support"]), 4),
                "confidence": round(float(r["confidence"]), 4),
                "lift": round(float(r["lift"]), 3),
            })
    return {"n_orders": len(transactions), "n_multi_item_orders": len(multi),
            "runtime_ms": runtime_ms, "rules": rules}


def export_combos_xlsx(rules: list[dict], discount_pct: float = 0.05) -> bytes:
    """Xuất danh sách combo gợi ý ra Excel.

    LƯU Ý: cột chỉ là cấu trúc tạm; cần đối chiếu và đổi tên theo file mẫu đăng hàng loạt
    chính thức tải từ Kênh Người Bán Shopee.
    """
    seen, rows = set(), []
    for r in rules:
        items = tuple(sorted(r["antecedents"] + r["consequents"]))
        if items in seen:
            continue
        seen.add(items)
        rows.append({
            "Tên combo": " + ".join(items),
            "Sản phẩm trong combo": "; ".join(items),
            "Số lượng SP": len(items),
            "Giảm giá combo (%)": round(discount_pct * 100, 1),
            "Support": r["support"],
            "Confidence": r["confidence"],
            "Lift": r["lift"],
        })
    out = io.BytesIO()
    pd.DataFrame(rows).to_excel(out, index=False, sheet_name="Combo")
    return out.getvalue()


def _onehot(transactions: list[list[str]]) -> pd.DataFrame:
    te = TransactionEncoder()
    return pd.DataFrame(te.fit(transactions).transform(transactions), columns=te.columns_)


def benchmark(transactions: list[list[str]], supports: list[float], repeats: int = 3) -> dict:
    """So sánh FP-Growth và Apriori trên cùng dữ liệu: thời gian (trung vị) và tính nhất quán kết quả."""
    if len(transactions) < 2:
        return {"n_orders": len(transactions), "n_items": 0, "rows": []}
    onehot = _onehot(transactions)
    rows = []
    for sup in supports:
        times, results = {}, {}
        for name, fn in (("fpgrowth", fpgrowth), ("apriori", apriori)):
            runs = []
            for _ in range(max(1, repeats)):
                t0 = time.perf_counter()
                res = fn(onehot, min_support=sup, use_colnames=True)
                runs.append((time.perf_counter() - t0) * 1000)
            times[name] = round(statistics.median(runs), 2)
            results[name] = {frozenset(i) for i in res["itemsets"]}
        rows.append({
            "min_support": sup,
            "n_itemsets": len(results["fpgrowth"]),
            "fpgrowth_ms": times["fpgrowth"],
            "apriori_ms": times["apriori"],
            "speedup": round(times["apriori"] / times["fpgrowth"], 2) if times["fpgrowth"] > 0 else None,
            "same_result": results["fpgrowth"] == results["apriori"],
        })
    return {"n_orders": len(transactions), "n_items": onehot.shape[1], "rows": rows}
