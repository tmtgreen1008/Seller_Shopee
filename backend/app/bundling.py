"""Phân hệ 4: khai phá luật kết hợp (FP-Growth) và xuất Excel combo."""
import io
import re
import statistics
import time
import unicodedata

import pandas as pd
from mlxtend.frequent_patterns import apriori, association_rules, fpgrowth
from mlxtend.preprocessing import TransactionEncoder

# Tên cột có thể gặp trong file đơn hàng xuất từ Shopee (so khớp không phân biệt hoa thường)
ORDER_COLS = ["mã đơn hàng", "order id", "order_id", "order_sn"]
ITEM_COLS = ["tên sản phẩm", "sku sản phẩm", "tên sản phẩm/sku", "product name", "item", "sku"]
# Kế hoạch gửi kho khớp với danh mục sản phẩm theo SKU, nên ưu tiên cột SKU nếu file có
SKU_COLS = ["sku sản phẩm", "sku phân loại hàng", "mã sku", "sku", "seller sku"]

MAX_ROWS = 200_000  # giới hạn để một file không chiếm máy chủ quá lâu


def norm_text(s) -> str:
    """Chuẩn hóa chuỗi tiếng Việt: dựng sẵn dấu (NFC) và gộp khoảng trắng.

    File xuất từ Excel/Mac có thể lưu "Áo" ở dạng tổ hợp (NFD); không chuẩn hóa thì cùng một
    sản phẩm bị coi là hai.
    """
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(s))).strip()


def _find_col(df: pd.DataFrame, candidates: list[str]) -> str | None:
    lowered = {norm_text(c).lower(): c for c in df.columns}
    for name in candidates:
        if name in lowered:
            return lowered[name]
    return None


def read_orders(content: bytes, filename: str) -> pd.DataFrame:
    buf = io.BytesIO(content)
    if filename.lower().endswith((".xlsx", ".xlsm")):
        df = pd.read_excel(buf, nrows=MAX_ROWS + 1)
    else:
        df = None
        # UTF-8 (có/không BOM) là phổ biến; UTF-16 khi lưu "Unicode Text" từ Excel; cp1258 cho file cũ.
        # sep=None để tự nhận dấu phẩy hay chấm phẩy (Excel bản tiếng Việt hay dùng chấm phẩy).
        for enc in ("utf-8-sig", "utf-16", "cp1258"):
            try:
                df = pd.read_csv(io.BytesIO(content), encoding=enc, sep=None, engine="python", nrows=MAX_ROWS + 1)
                break
            except (UnicodeError, UnicodeDecodeError):
                continue
        if df is None:
            raise ValueError("Không đọc được bảng mã của file CSV. Hãy lưu lại dạng CSV UTF-8.")
    if len(df) > MAX_ROWS:
        raise ValueError(f"File có hơn {MAX_ROWS:,} dòng. Hãy chia nhỏ theo khoảng thời gian.")
    return df


def build_transactions(df: pd.DataFrame, order_col: str | None = None,
                       item_col: str | None = None) -> list[list[str]]:
    order_col = order_col or _find_col(df, ORDER_COLS)
    item_col = item_col or _find_col(df, ITEM_COLS)
    if not order_col or not item_col:
        raise ValueError(
            f"Không nhận diện được cột mã đơn / sản phẩm. Các cột hiện có: {list(df.columns)}")
    d = df[[order_col, item_col]].dropna().astype(str)
    d[item_col] = d[item_col].map(norm_text)
    d = d[d[item_col] != ""]
    # Khác nhau chỉ ở chữ hoa/thường là cùng một sản phẩm; giữ cách viết gặp đầu tiên để hiển thị
    display = {}
    for name in d[item_col]:
        display.setdefault(name.casefold(), name)
    d[item_col] = d[item_col].map(lambda n: display[n.casefold()])
    return [sorted(set(items)) for items in d.groupby(order_col)[item_col].apply(list)]


def check_thresholds(min_support: float, min_confidence: float, min_lift: float) -> None:
    if not 0 < min_support <= 1:
        raise ValueError("Tần suất tối thiểu phải lớn hơn 0% và không quá 100%")
    if not 0 <= min_confidence <= 1:
        raise ValueError("Độ tin cậy phải từ 0% đến 100%")
    if not 0 <= min_lift < float("inf"):
        raise ValueError("Lift phải là số không âm")


def mine_rules(transactions: list[list[str]], min_support: float = 0.02,
               min_confidence: float = 0.3, min_lift: float = 1.0) -> dict:
    check_thresholds(min_support, min_confidence, min_lift)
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
    df = pd.DataFrame(rows, columns=["Tên combo", "Sản phẩm trong combo", "Số lượng SP", "Giảm giá combo (%)",
                                     "Support", "Confidence", "Lift"])
    for col in ("Tên combo", "Sản phẩm trong combo"):
        df[col] = df[col].map(_safe_cell)
    df.to_excel(out, index=False, sheet_name="Combo")
    return out.getvalue()


def _safe_cell(v: str) -> str:
    """Chặn chèn công thức: ô bắt đầu bằng = + - @ bị Excel hiểu là công thức (ví dụ =HYPERLINK)."""
    return "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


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
