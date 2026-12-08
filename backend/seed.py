"""Nạp dữ liệu mẫu: tài khoản Admin + bảng phí.

Chạy:  python seed.py
Đổi tài khoản Admin bằng biến môi trường ADMIN_EMAIL / ADMIN_PASSWORD.
Có thể chạy lại nhiều lần (không tạo trùng).

LƯU Ý: tỷ lệ phí bên dưới là SỐ LIỆU MẪU để demo, KHÔNG phải bảng phí chính thức.
Hãy đối chiếu với chính sách Shopee hiện hành rồi sửa qua trang Admin / API /api/fees.
"""
import os
import sys
from datetime import date

if hasattr(sys.stdout, "reconfigure"):  # console Windows không phải UTF-8 vẫn in được tiếng Việt
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from sqlalchemy import select

from app import config
from app.db import Base, SessionLocal, engine
import json

from app.models import BannedKeyword, FbsConfig, FeeRule, User
from app.security import hash_password

ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@launchpad.local")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD") or config.DEV_ADMIN_PASSWORD  # mặc định chỉ dùng khi phát triển

if config.IS_PRODUCTION:
    _problems = [p for p in (config.secret_problem(), config.admin_password_problem(os.getenv("ADMIN_PASSWORD"))) if p]
    if _problems:
        sys.exit("Không tạo dữ liệu ở production: " + "; ".join(_problems) + ". Xem backend/.env.example.")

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

# (từ khóa, mức độ, lý do) - DANH SÁCH MẪU, cần đối chiếu quy định đăng bán của Shopee
BANNED = [
    ("tốt nhất", "medium", "Từ so sánh tuyệt đối, khó chứng minh"),
    ("số 1", "medium", "Từ so sánh tuyệt đối, khó chứng minh"),
    ("rẻ nhất", "medium", "Từ so sánh tuyệt đối, khó chứng minh"),
    ("cam kết 100%", "medium", "Cam kết tuyệt đối"),
    ("hàng fake", "high", "Nhắc đến hàng giả/nhái"),
    ("hàng nhái", "high", "Nhắc đến hàng giả/nhái"),
    ("super fake", "high", "Nhắc đến hàng giả/nhái"),
    ("chữa bệnh", "high", "Công dụng y tế không được phép với hàng thông thường"),
    ("đặc trị", "high", "Công dụng y tế không được phép với hàng thông thường"),
    ("giảm cân nhanh", "high", "Cam kết công dụng sức khỏe"),
    ("tiktok", "medium", "Nhắc đến nền tảng khác"),
    ("lazada", "medium", "Nhắc đến nền tảng khác"),
    ("zalo", "high", "Dẫn khách ra ngoài sàn"),
    ("inbox shop", "low", "Có thể dẫn giao dịch ngoài sàn"),
]


def main() -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if not db.scalar(select(User).where(User.email == ADMIN_EMAIL)):
            db.add(User(email=ADMIN_EMAIL, password_hash=hash_password(ADMIN_PASSWORD),
                        role="admin", experience_level="expert"))
            print(f"Đã tạo Admin: {ADMIN_EMAIL}")
            if ADMIN_PASSWORD == config.DEV_ADMIN_PASSWORD:
                print("Cảnh báo: Admin đang dùng mật khẩu mặc định, chỉ phù hợp khi phát triển.")
        added = 0
        for cat, com, pay, fs, vx, fixed in FEES:
            if db.scalar(select(FeeRule).where(FeeRule.category == cat)):
                continue
            db.add(FeeRule(category=cat, commission_rate=com, payment_rate=pay,
                           freeship_xtra_rate=fs, voucher_xtra_rate=vx, fixed_fee=fixed,
                           effective_date=config.today_vn(), note=NOTE))
            added += 1
        for kw, sev, reason in BANNED:
            if not db.scalar(select(BannedKeyword).where(BannedKeyword.keyword == kw)):
                db.add(BannedKeyword(keyword=kw, severity=sev, reason=reason))
        if not db.scalar(select(FbsConfig)):
            # BIỂU PHÍ FBS MẪU - không phải số chính thức, cần đối chiếu chính sách FBS hiện hành
            db.add(FbsConfig(
                tiers=json.dumps([{"max_weight_g": 200, "fee": 6000}, {"max_weight_g": 500, "fee": 8000},
                                  {"max_weight_g": 1000, "fee": 10000}, {"max_weight_g": 2000, "fee": 14000}]),
                extra_per_500g=2000, storage_per_m3_day=5000, long_term_after_days=90,
                long_term_per_m3_day=15000, inbound_per_unit=500, effective_date=config.today_vn(),
                note="Số liệu mẫu để demo - cần đối chiếu biểu phí FBS hiện hành"))
        db.commit()
        print(f"Đã thêm {added} dòng phí mẫu, từ khóa cấm mẫu và biểu phí FBS mẫu.")


if __name__ == "__main__":
    main()
