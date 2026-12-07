"""Sinh file đơn hàng GIẢ LẬP để thử/đánh giá thuật toán.

Dùng:  python scripts/gen_orders.py [số_đơn] [số_sản_phẩm] [file_ra]
Dữ liệu có sẵn vài nhóm sản phẩm hay mua cùng nhau, nên luật tìm được là có chủ đích.
KHÔNG phải dữ liệu thật; khi viết báo cáo cần nêu rõ.
"""
import csv
import random
import sys
from datetime import date, timedelta

n_orders = int(sys.argv[1]) if len(sys.argv) > 1 else 5000
n_items = int(sys.argv[2]) if len(sys.argv) > 2 else 60
out = sys.argv[3] if len(sys.argv) > 3 else "don_hang_gia_lap.csv"

random.seed(42)
items = [f"SP{i:03d}" for i in range(n_items)]
weights = [1 / (i + 1) ** 0.8 for i in range(n_items)]  # phân phối lệch: vài SP bán chạy
groups = [random.sample(items[:20], random.randint(2, 4)) for _ in range(8)]  # nhóm mua cùng

with open(out, "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["Mã đơn hàng", "Ngày đặt hàng", "Tên sản phẩm", "Số lượng"])
    start = date.today() - timedelta(days=89)  # đơn rải đều trong 90 ngày gần nhất
    for i in range(n_orders):
        day = (start + timedelta(days=random.randrange(90))).isoformat()
        basket = set(random.choices(items, weights, k=random.choice([1, 1, 2, 3, 4])))
        if random.random() < 0.35:
            basket |= set(random.choice(groups))
        for it in basket:
            w.writerow([f"DH{i:06d}", day, it, random.choice([1, 1, 1, 2])])
print(f"Đã ghi {out}")
