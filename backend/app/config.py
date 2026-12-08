"""Cấu hình đọc từ biến môi trường (và file backend/.env nếu có).

APP_ENV=production bật chế độ triển khai: ứng dụng từ chối khởi động khi còn
khóa bí mật hoặc mật khẩu Admin mặc định của môi trường phát triển.
"""
import os
import pathlib
from datetime import date, datetime, timedelta, timezone

_env = pathlib.Path(__file__).resolve().parents[1] / ".env"
if _env.exists():
    for _line in _env.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _v = _line.split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))

DEV_SECRET_KEY = "dev-only-change-me"
DEV_ADMIN_PASSWORD = "admin123456"
MIN_SECRET_LEN = 32
MIN_PASSWORD_LEN = 8
MIN_ADMIN_PASSWORD_LEN = 12

APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
IS_PRODUCTION = APP_ENV == "production"
SECRET_KEY = os.getenv("SECRET_KEY") or DEV_SECRET_KEY
CORS_ORIGINS = [o.strip().rstrip("/") for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()]
TOKEN_MINUTES = int(os.getenv("TOKEN_MINUTES", "480"))


def secret_problem(secret: str = SECRET_KEY) -> str | None:
    if secret == DEV_SECRET_KEY:
        return "SECRET_KEY chưa được đặt (đang dùng khóa mặc định của môi trường phát triển)"
    if len(secret) < MIN_SECRET_LEN:
        return f"SECRET_KEY quá ngắn, cần ít nhất {MIN_SECRET_LEN} ký tự"
    return None


def admin_password_problem(password: str | None) -> str | None:
    if not password or password == DEV_ADMIN_PASSWORD:
        return "ADMIN_PASSWORD chưa được đặt (không dùng mật khẩu mặc định khi triển khai)"
    if len(password) < MIN_ADMIN_PASSWORD_LEN:
        return f"ADMIN_PASSWORD quá ngắn, cần ít nhất {MIN_ADMIN_PASSWORD_LEN} ký tự"
    return None


def check_production(is_production: bool = IS_PRODUCTION, secret: str = SECRET_KEY, origins: list[str] | None = None) -> None:
    """Dừng khởi động nếu cấu hình triển khai chưa an toàn."""
    if not is_production:
        return
    problems = [p for p in [secret_problem(secret)] if p]
    if any(o == "*" or "localhost" in o or "127.0.0.1" in o for o in (CORS_ORIGINS if origins is None else origins)):
        problems.append("CORS_ORIGINS phải là địa chỉ giao diện thật, không phải localhost hay *")
    if problems:
        raise RuntimeError("Cấu hình chưa an toàn để triển khai: " + "; ".join(problems))


# Việt Nam không đổi giờ theo mùa nên dùng độ lệch cố định UTC+7 (không cần gói tzdata trên Windows).
VN_TZ = timezone(timedelta(hours=7), "Asia/Ho_Chi_Minh")


def today_vn() -> date:
    """Ngày hiện tại theo giờ Việt Nam, dùng để xác định dòng phí nào đang áp dụng.

    Máy chủ thuê ngoài thường chạy giờ UTC; dùng date.today() thì phí mới sẽ lệch 7 tiếng.
    """
    return datetime.now(VN_TZ).date()


def utcnow() -> datetime:
    """Thời điểm UTC không kèm múi giờ (SQLite lưu dạng này); API trả ra kèm hậu tố Z."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
