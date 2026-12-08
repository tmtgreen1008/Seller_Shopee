from datetime import date, datetime
from sqlalchemy import String, Float, Integer, Date, DateTime, ForeignKey, Boolean, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .config import today_vn, utcnow
from .db import Base


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="seller")  # seller | admin
    experience_level: Mapped[str] = mapped_column(String(20), default="beginner")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    shops: Mapped[list["Shop"]] = relationship(back_populates="owner")


class Shop(Base):
    __tablename__ = "shops"
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(255))
    category: Mapped[str] = mapped_column(String(100))
    freeship_xtra: Mapped[bool] = mapped_column(Boolean, default=False)
    voucher_xtra: Mapped[bool] = mapped_column(Boolean, default=False)
    uses_fbs: Mapped[bool] = mapped_column(Boolean, default=False)
    owner: Mapped[User] = relationship(back_populates="shops")


class FeeRule(Base):
    """Bảng phí do Admin cấu hình; effective_date để lưu lịch sử thay đổi."""
    __tablename__ = "fee_rules"
    id: Mapped[int] = mapped_column(primary_key=True)
    category: Mapped[str] = mapped_column(String(100), index=True)
    commission_rate: Mapped[float] = mapped_column(Float)
    payment_rate: Mapped[float] = mapped_column(Float, default=0.05)
    freeship_xtra_rate: Mapped[float] = mapped_column(Float, default=0.0)
    voucher_xtra_rate: Mapped[float] = mapped_column(Float, default=0.0)
    fixed_fee: Mapped[float] = mapped_column(Float, default=0.0)
    effective_date: Mapped[date] = mapped_column(Date, default=today_vn)
    note: Mapped[str] = mapped_column(String(500), default="")


class BannedKeyword(Base):
    """Từ khóa dễ vi phạm chính sách; Admin quản lý."""
    __tablename__ = "banned_keywords"
    id: Mapped[int] = mapped_column(primary_key=True)
    keyword: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    severity: Mapped[str] = mapped_column(String(10), default="medium")  # low | medium | high
    reason: Mapped[str] = mapped_column(String(500), default="")


class SavedItem(Base):
    """Lịch sử người dùng lưu: kịch bản định giá (pricing) hoặc bản niêm yết (listing)."""
    __tablename__ = "saved_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20), index=True)
    title: Mapped[str] = mapped_column(String(255))
    payload: Mapped[str] = mapped_column(Text)  # JSON
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class FbsConfig(Base):
    """Biểu phí FBS theo phiên bản (ngày hiệu lực); tiers là JSON [{max_weight_g, fee}]."""
    __tablename__ = "fbs_configs"
    id: Mapped[int] = mapped_column(primary_key=True)
    tiers: Mapped[str] = mapped_column(Text)
    extra_per_500g: Mapped[float] = mapped_column(Float, default=0.0)
    storage_per_m3_day: Mapped[float] = mapped_column(Float, default=0.0)
    long_term_after_days: Mapped[int] = mapped_column(Integer, default=90)
    long_term_per_m3_day: Mapped[float] = mapped_column(Float, default=0.0)
    inbound_per_unit: Mapped[float] = mapped_column(Float, default=0.0)
    effective_date: Mapped[date] = mapped_column(Date, default=today_vn)
    note: Mapped[str] = mapped_column(String(500), default="")


class Product(Base):
    """Danh mục sản phẩm của người bán: SKU khớp với tên/SKU trong file đơn hàng."""
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    sku: Mapped[str] = mapped_column(String(255))
    name: Mapped[str] = mapped_column(String(255))
    cost: Mapped[float] = mapped_column(Float, default=0.0)
    price: Mapped[float] = mapped_column(Float, default=0.0)
    weight_g: Mapped[float] = mapped_column(Float, default=0.0)
    length_cm: Mapped[float] = mapped_column(Float, default=0.0)
    width_cm: Mapped[float] = mapped_column(Float, default=0.0)
    height_cm: Mapped[float] = mapped_column(Float, default=0.0)
    stock_fbs: Mapped[float] = mapped_column(Float, default=0.0)  # tồn hiện có trong kho FBS


class AuditLog(Base):
    """Nhật ký thao tác của Admin: ai làm gì, lúc nào."""
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    actor_email: Mapped[str] = mapped_column(String(255))
    action: Mapped[str] = mapped_column(String(50), index=True)
    detail: Mapped[str] = mapped_column(String(1000), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
