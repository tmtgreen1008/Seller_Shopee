"""Nạp dữ liệu mẫu: tài khoản Admin + bảng phí.

Chạy:  python seed.py
Đổi tài khoản Admin bằng biến môi trường ADMIN_EMAIL / ADMIN_PASSWORD.
Có thể chạy lại nhiều lần (không tạo trùng).

LƯU Ý: tỷ lệ phí bên dưới là SỐ LIỆU MẪU để demo, KHÔNG phải bảng phí chính thức.
Hãy đối chiếu với chính sách Shopee hiện hành rồi sửa qua trang Admin / API /api/fees.
"""
import os
from datetime import date

from sqlalchemy import select

from app.db import Base, SessionLocal, engine
from app.models import FeeRule, User
from app.security import hash_password

ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@launchpad.local")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123456")  # chỉ dùng khi phát triển

NOTE = "Số liệu mẫu để demo - cần đối chiếu chính sách phí Shopee hiện hành"
# (ngành hàng, phí cố định, phí thanh toán, Freeship Xtra, Voucher Xtra, phí hạ tầng/đơn)
FEES = [
    ("Thời trang nữ",        0.08, 0.05, 0.06, 0.03, 3000),
    ("Thời trang nam",       0.08, 0.05, 0.06, 0.03, 3000),
    ("Mỹ phẩm & làm đẹp",    0.09, 0.05, 0.06, 0.03, 3000),
    ("Điện thoại & phụ kiện", 0.05, 0.05, 0.06, 0.03, 3000),
    ("Nhà cửa & đời sống",   0.08, 0.05, 0.06, 0.03, 3000),
    ("Đồ chơi",              0.07, 0.05, 0.06, 0.03, 3000),
    ("Thực phẩm",            0.06, 0.05, 0.06, 0.03, 3000),
]


def main() -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if not db.scalar(select(User).where(User.email == ADMIN_EMAIL)):
            db.add(User(email=ADMIN_EMAIL, password_hash=hash_password(ADMIN_PASSWORD),
                        role="admin", experience_level="expert"))
            print(f"Đã tạo Admin: {ADMIN_EMAIL}")
        added = 0
        for cat, com, pay, fs, vx, fixed in FEES:
            if db.scalar(select(FeeRule).where(FeeRule.category == cat)):
                continue
            db.add(FeeRule(category=cat, commission_rate=com, payment_rate=pay,
                           freeship_xtra_rate=fs, voucher_xtra_rate=vx, fixed_fee=fixed,
                           effective_date=date.today(), note=NOTE))
            added += 1
        db.commit()
        print(f"Đã thêm {added} dòng phí mẫu.")


if __name__ == "__main__":
    main()
