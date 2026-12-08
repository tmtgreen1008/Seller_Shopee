import json
import time
from datetime import date
from typing import Optional

from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import bundling, config, fbs, listing, pricing
from .db import Base, SessionLocal, engine, get_db
from .models import AuditLog, BannedKeyword, FbsConfig, FeeRule, Product, SavedItem, Shop, User
from .security import (create_token, current_user, hash_password,
                       require_admin, verify_password)

config.check_production()
Base.metadata.create_all(engine)

if config.IS_PRODUCTION:
    with SessionLocal() as _db:
        for _u in _db.scalars(select(User).where(User.role == "admin")):
            if verify_password(config.DEV_ADMIN_PASSWORD, _u.password_hash):
                raise RuntimeError(f"Cấu hình chưa an toàn để triển khai: quản trị viên {_u.email} còn dùng mật khẩu mặc định. "
                                   "Hãy đổi mật khẩu ở môi trường phát triển hoặc tạo lại dữ liệu với ADMIN_PASSWORD mới.")

# Ở production không công khai tài liệu API
app = FastAPI(title="Shopee Launchpad API", **({"docs_url": None, "redoc_url": None, "openapi_url": None} if config.IS_PRODUCTION else {}))
app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS,
                   allow_methods=["*"], allow_headers=["*"])


@app.exception_handler(RequestValidationError)
async def _validation_error(_, exc: RequestValidationError):
    """Trả lỗi 422 không kèm giá trị đã gửi: giá trị Infinity/NaN hay file lớn không đưa được
    vào JSON (gây lỗi 500), và cũng không cần lặp lại dữ liệu người dùng trong phản hồi."""
    errors = [{"loc": [str(x) for x in e.get("loc", ())], "msg": str(e.get("msg", "")), "type": e.get("type")}
              for e in exc.errors()]
    msgs = [e["msg"].removeprefix("Value error, ") for e in errors if e["type"] == "value_error"]
    return JSONResponse(status_code=422, content={"detail": msgs[0] if len(msgs) == 1 else errors})


class In(BaseModel):
    """Lớp gốc cho dữ liệu gửi lên: bỏ khoảng trắng thừa ở chuỗi (nên "   " không qua được min_length=1)
    và từ chối Infinity/NaN (JSON của trình duyệt có thể gửi, lưu vào DB rồi thì mọi lần đọc đều lỗi)."""
    model_config = ConfigDict(str_strip_whitespace=True, allow_inf_nan=False)


def _iso_utc(dt) -> str:
    return dt.isoformat() + "Z"


def audit(db: Session, actor: User, action: str, detail: str = "") -> None:
    """Ghi nhật ký; commit do nơi gọi thực hiện cùng thay đổi chính."""
    db.add(AuditLog(actor_email=actor.email, action=action, detail=detail[:1000]))


# ---------- Auth ----------
class RegisterIn(BaseModel):
    email: str = Field(min_length=3, max_length=254, pattern=r"^\s*[^@\s]+@[^@\s]+\.[^@\s]+\s*$")
    password: str = Field(min_length=config.MIN_PASSWORD_LEN, max_length=72)

    @field_validator("email")
    @classmethod
    def _email_lower(cls, v: str) -> str:
        return v.strip().lower()  # S@x.vn và s@x.vn là một tài khoản


# Chống dò mật khẩu, đếm số lần sai trong 10 phút theo hai khóa:
#  - (địa chỉ IP, email): quá 5 lần thì tạm chặn email đó TỪ IP đó. Kẻ xấu cố tình nhập sai
#    chỉ tự chặn mình, chủ tài khoản đăng nhập từ máy khác vẫn vào được.
#  - riêng địa chỉ IP: quá 30 lần thì chặn IP, để không thử lần lượt hàng loạt email.
# Lưu trong bộ nhớ tiến trình, đủ cho một máy chủ đơn; chạy nhiều tiến trình thì cần kho dùng chung.
LOGIN_MAX_FAILS, LOGIN_MAX_FAILS_PER_IP, LOGIN_WINDOW = 5, 30, 600
_login_fails: dict[str, list[float]] = {}


def _sweep_login_fails() -> None:
    now = time.monotonic()
    for k in [k for k, v in _login_fails.items() if not v or now - v[-1] >= LOGIN_WINDOW]:
        del _login_fails[k]


def _recent_fails(key: str) -> list[float]:
    now = time.monotonic()
    fails = [t for t in _login_fails.get(key, []) if now - t < LOGIN_WINDOW]
    if fails:
        _login_fails[key] = fails
    else:
        _login_fails.pop(key, None)
    return fails


def _user_by_email(db: Session, email: str) -> Optional[User]:
    return db.scalar(select(User).where(func.lower(User.email) == email.strip().lower()))


@app.post("/api/auth/register")
def register(body: RegisterIn, db: Session = Depends(get_db)):
    if _user_by_email(db, body.email):
        raise HTTPException(409, "Email đã tồn tại")
    user = User(email=body.email, password_hash=hash_password(body.password),
                experience_level="unset")
    db.add(user)
    db.commit()
    return {"id": user.id, "email": user.email}


@app.post("/api/auth/login")
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    email = form.username.strip().lower()
    if len(email) > 254 or len(form.password) > 1024:
        raise HTTPException(401, "Sai email hoặc mật khẩu")
    ip = request.client.host if request.client else "?"
    key, ip_key = f"{ip}|{email}", f"ip|{ip}"
    if len(_recent_fails(key)) >= LOGIN_MAX_FAILS or len(_recent_fails(ip_key)) >= LOGIN_MAX_FAILS_PER_IP:
        raise HTTPException(429, "Đăng nhập sai quá nhiều lần. Hãy thử lại sau 10 phút.")
    user = _user_by_email(db, email)
    if not user or not verify_password(form.password, user.password_hash):
        if len(_login_fails) > 10_000:
            _sweep_login_fails()
        now = time.monotonic()
        _login_fails.setdefault(key, []).append(now)
        _login_fails.setdefault(ip_key, []).append(now)
        raise HTTPException(401, "Sai email hoặc mật khẩu")
    _login_fails.pop(key, None)
    if not user.is_active:
        raise HTTPException(403, "Tài khoản đã bị khóa. Hãy liên hệ quản trị viên.")
    return {"access_token": create_token(user), "token_type": "bearer", "role": user.role}


class PasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=config.MIN_PASSWORD_LEN, max_length=72)


@app.put("/api/me/password")
def change_password(body: PasswordIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(400, "Mật khẩu hiện tại không đúng")
    if body.new_password == body.current_password:
        raise HTTPException(400, "Mật khẩu mới phải khác mật khẩu hiện tại")
    if user.role == "admin" and len(body.new_password) < config.MIN_ADMIN_PASSWORD_LEN:
        raise HTTPException(400, f"Mật khẩu quản trị viên cần ít nhất {config.MIN_ADMIN_PASSWORD_LEN} ký tự")
    user.password_hash = hash_password(body.new_password)
    if user.role == "admin":
        audit(db, user, "user.password", user.email)
    db.commit()
    # Token cũ hết hiệu lực ngay; trả token mới để phiên hiện tại tiếp tục
    return {"access_token": create_token(user), "token_type": "bearer"}


# ---------- Me ----------
class ShopIn(In):
    name: str = Field(min_length=1, max_length=120)
    category: str = Field(min_length=1, max_length=120)
    freeship_xtra: bool = False
    voucher_xtra: bool = False
    uses_fbs: bool = False


def _me(user: User, db: Session) -> dict:
    shop = db.scalar(select(Shop).where(Shop.owner_id == user.id).order_by(Shop.id))
    return {"id": user.id, "email": user.email, "role": user.role,
            "experience_level": user.experience_level,
            "onboarded": user.role == "admin" or (user.experience_level != "unset" and shop is not None),
            "shop": None if not shop else {
                "id": shop.id, "name": shop.name, "category": shop.category,
                "freeship_xtra": shop.freeship_xtra, "voucher_xtra": shop.voucher_xtra,
                "uses_fbs": shop.uses_fbs}}


@app.get("/api/me")
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _me(user, db)


class OnboardIn(In):
    experience_level: str = Field(pattern="^(beginner|some|experienced)$")
    shop: ShopIn


@app.put("/api/me/onboarding")
def onboarding(body: OnboardIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    user.experience_level = body.experience_level
    shop = db.scalar(select(Shop).where(Shop.owner_id == user.id).order_by(Shop.id))
    if shop:
        for k, v in body.shop.model_dump().items():
            setattr(shop, k, v)
    else:
        db.add(Shop(owner_id=user.id, **body.shop.model_dump()))
    db.commit()
    return _me(user, db)


@app.get("/api/categories")
def categories(_: User = Depends(current_user), db: Session = Depends(get_db)):
    return sorted({r for r in db.scalars(select(FeeRule.category))})


# ---------- Saved history ----------
class SaveIn(In):
    kind: str = Field(pattern="^(pricing|listing)$")
    title: str = Field(min_length=1, max_length=255)
    payload: dict

    @field_validator("payload")
    @classmethod
    def _payload_ok(cls, v: dict) -> dict:
        try:
            raw = json.dumps(v, ensure_ascii=False, allow_nan=False)
        except ValueError:
            raise ValueError("Dữ liệu lưu có giá trị số không hợp lệ (vô cực hoặc NaN)")
        if len(raw) > 100_000:
            raise ValueError("Dữ liệu lưu quá lớn (tối đa 100 KB)")
        return v


@app.get("/api/history")
def history(kind: Optional[str] = None, limit: int = Query(20, ge=1, le=100),
            user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = select(SavedItem).where(SavedItem.user_id == user.id)
    if kind:
        q = q.where(SavedItem.kind == kind)
    rows = db.scalars(q.order_by(SavedItem.id.desc()).limit(limit)).all()
    return [{"id": r.id, "kind": r.kind, "title": r.title, "payload": json.loads(r.payload),
             "created_at": _iso_utc(r.created_at)} for r in rows]


@app.post("/api/history")
def save_history(body: SaveIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    item = SavedItem(user_id=user.id, kind=body.kind, title=body.title,
                     payload=json.dumps(body.payload, ensure_ascii=False))
    db.add(item)
    db.commit()
    return {"id": item.id}


@app.delete("/api/history/{item_id}")
def delete_history(item_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    item = db.get(SavedItem, item_id)
    if not item or item.user_id != user.id:
        raise HTTPException(404, "Không tìm thấy mục đã lưu")
    db.delete(item)
    db.commit()
    return {"ok": True}


# ---------- Shop ----------
@app.post("/api/shops")
def create_shop(body: ShopIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    shop = Shop(owner_id=user.id, **body.model_dump())
    db.add(shop)
    db.commit()
    return {"id": shop.id, **body.model_dump()}


@app.get("/api/shops")
def list_shops(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Shop).where(Shop.owner_id == user.id)).all()
    return [{"id": s.id, "name": s.name, "category": s.category, "freeship_xtra": s.freeship_xtra,
             "voucher_xtra": s.voucher_xtra, "uses_fbs": s.uses_fbs} for s in rows]


# ---------- Fee rules (Admin) ----------
class FeeRuleIn(In):
    category: str = Field(min_length=1, max_length=100)
    commission_rate: float = Field(ge=0, lt=1)
    payment_rate: float = Field(0.05, ge=0, lt=1)
    freeship_xtra_rate: float = Field(0, ge=0, lt=1)
    voucher_xtra_rate: float = Field(0, ge=0, lt=1)
    fixed_fee: float = Field(0, ge=0)
    effective_date: date = Field(default_factory=config.today_vn)
    note: str = Field("", max_length=500)

    @model_validator(mode="after")
    def _total_below_100(self):
        total = self.commission_rate + self.payment_rate + self.freeship_xtra_rate + self.voucher_xtra_rate
        if total >= 1:
            raise ValueError(f"Tổng các loại phí là {total:.0%}, phải dưới 100% giá bán")
        return self


def _latest_rule(db: Session, category: str) -> Optional[FeeRule]:
    return db.scalar(select(FeeRule).where(FeeRule.category == category,
                                           FeeRule.effective_date <= config.today_vn())
                     .order_by(FeeRule.effective_date.desc(), FeeRule.id.desc()))


@app.get("/api/fees")
def list_fees(_: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(FeeRule).order_by(FeeRule.category, FeeRule.effective_date.desc(), FeeRule.id.desc())).all()
    today, seen, out = config.today_vn(), set(), []
    for r in rows:
        d = {c.name: getattr(r, c.name) for c in FeeRule.__table__.columns}
        if r.effective_date > today:
            d["state"] = "upcoming"
        elif r.category not in seen:
            d["state"] = "active"
            seen.add(r.category)
        else:
            d["state"] = "history"
        out.append(d)
    return out


@app.post("/api/fees")
def add_fee(body: FeeRuleIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    data = body.model_dump()
    data["category"] = " ".join(body.category.split())
    if not data["category"]:
        raise HTTPException(422, "Tên ngành hàng không được để trống")
    if db.scalar(select(FeeRule).where(FeeRule.category == data["category"],
                                       FeeRule.effective_date == body.effective_date)):
        raise HTTPException(409, f"Ngành '{data['category']}' đã có dòng phí hiệu lực ngày {body.effective_date:%d/%m/%Y}. Hãy chọn ngày khác.")
    rule = FeeRule(**data)
    db.add(rule)
    audit(db, admin, "fee.add", f"{rule.category}, hiệu lực {rule.effective_date}: cố định {rule.commission_rate:.1%}, "
          f"thanh toán {rule.payment_rate:.1%}, Freeship {rule.freeship_xtra_rate:.1%}, "
          f"Voucher {rule.voucher_xtra_rate:.1%}, phí/đơn {rule.fixed_fee:,.0f}đ")
    db.commit()
    return {"id": rule.id}


# ---------- Guided Listing & Compliance ----------
class ListingIn(In):
    brand: str = ""
    product_type: str = Field(min_length=1)
    feature: str = ""
    material: str = ""
    spec: str = ""
    audience: str = ""
    origin: str = ""
    selling_points: str = ""
    usage: str = ""


def _banned(db: Session) -> list[dict]:
    return [{"keyword": b.keyword, "severity": b.severity, "reason": b.reason}
            for b in db.scalars(select(BannedKeyword))]


@app.post("/api/listing/optimize")
def optimize_listing(body: ListingIn, _: User = Depends(current_user), db: Session = Depends(get_db)):
    return listing.optimize(body.model_dump(), _banned(db))


class CheckIn(In):
    text: str


@app.post("/api/compliance/check")
def check_text(body: CheckIn, _: User = Depends(current_user), db: Session = Depends(get_db)):
    return {"issues": listing.compliance_check(body.text, _banned(db))}


class BannedIn(In):
    keyword: str = Field(min_length=1)
    severity: str = Field("medium", pattern="^(low|medium|high)$")
    reason: str = ""


@app.get("/api/compliance/keywords")
def list_banned(_: User = Depends(current_user), db: Session = Depends(get_db)):
    return [{"id": b.id, "keyword": b.keyword, "severity": b.severity, "reason": b.reason}
            for b in db.scalars(select(BannedKeyword).order_by(BannedKeyword.keyword))]


@app.delete("/api/compliance/keywords/{kid}")
def delete_banned(kid: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = db.get(BannedKeyword, kid)
    if not row:
        raise HTTPException(404, "Không tìm thấy từ khóa")
    audit(db, admin, "keyword.delete", f"{row.keyword} ({row.severity})")
    db.delete(row)
    db.commit()
    return {"ok": True}


def _kw_exists(db: Session, keyword: str, exclude: Optional[int] = None) -> bool:
    q = select(BannedKeyword).where(func.lower(BannedKeyword.keyword) == keyword.lower())
    if exclude:
        q = q.where(BannedKeyword.id != exclude)
    return db.scalar(q) is not None


@app.post("/api/compliance/keywords")
def add_banned(body: BannedIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    kw = " ".join(body.keyword.split())
    if not kw:
        raise HTTPException(422, "Từ khóa không được để trống")
    if _kw_exists(db, kw):
        raise HTTPException(409, "Từ khóa đã tồn tại")
    db.add(BannedKeyword(keyword=kw, severity=body.severity, reason=body.reason.strip()))
    audit(db, admin, "keyword.add", f"{kw} ({body.severity})")
    db.commit()
    return {"ok": True}


@app.put("/api/compliance/keywords/{kid}")
def update_banned(kid: int, body: BannedIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = db.get(BannedKeyword, kid)
    if not row:
        raise HTTPException(404, "Không tìm thấy từ khóa")
    kw = " ".join(body.keyword.split())
    if not kw:
        raise HTTPException(422, "Từ khóa không được để trống")
    if _kw_exists(db, kw, exclude=kid):
        raise HTTPException(409, "Từ khóa đã tồn tại")
    audit(db, admin, "keyword.update", f"{row.keyword} ({row.severity}) → {kw} ({body.severity})")
    row.keyword, row.severity, row.reason = kw, body.severity, body.reason.strip()
    db.commit()
    return {"ok": True}


class BulkIn(In):
    text: str = Field(max_length=200_000)


SEVERITY_ALIASES = {"low": "low", "nhẹ": "low", "medium": "medium", "vừa": "medium", "high": "high", "nặng": "high"}


@app.post("/api/compliance/keywords/bulk")
def bulk_banned(body: BulkIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Mỗi dòng: từ khóa, mức độ (nhẹ/vừa/nặng, tùy chọn), lý do (tùy chọn)."""
    added, skipped, errors = 0, 0, []
    seen = {k.lower() for k in db.scalars(select(BannedKeyword.keyword))}
    for n, line in enumerate(body.text.splitlines(), 1):
        if not line.strip():
            continue
        parts = [p.strip() for p in line.split(",", 2)]
        kw = " ".join(parts[0].split())
        sev_raw = parts[1].lower() if len(parts) > 1 and parts[1] else "medium"
        sev = SEVERITY_ALIASES.get(sev_raw)
        if not kw or not sev:
            errors.append(f"Dòng {n}: " + ("thiếu từ khóa" if not kw else f"mức độ '{parts[1]}' không hợp lệ"))
            continue
        if kw.lower() in seen:
            skipped += 1
            continue
        seen.add(kw.lower())
        db.add(BannedKeyword(keyword=kw, severity=sev, reason=parts[2] if len(parts) > 2 else ""))
        added += 1
    if added:
        audit(db, admin, "keyword.bulk", f"Nhập hàng loạt: thêm {added}, bỏ qua {skipped} từ trùng")
    db.commit()
    return {"added": added, "skipped": skipped, "errors": errors[:20]}


# ---------- Smart Bundling ----------
MAX_UPLOAD_MB = 10


def _read_upload(file: UploadFile) -> bytes:
    """Đọc file tải lên, tối đa MAX_UPLOAD_MB. Chỉ nhận CSV/XLSX."""
    name = (file.filename or "").lower()
    if not name.endswith((".csv", ".xlsx", ".xlsm")):
        raise HTTPException(422, "Chỉ nhận file .csv hoặc .xlsx")
    limit = int(MAX_UPLOAD_MB * 1024 * 1024)
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, f"File lớn hơn {MAX_UPLOAD_MB} MB. Hãy lọc bớt khoảng thời gian rồi tải lại.")
    return data


# Các route xử lý file dùng `def` (không phải async def): FastAPI chạy chúng trong luồng riêng,
# nên một lần phân tích nặng không làm treo các yêu cầu của người dùng khác.
@app.post("/api/bundling/analyze")
def analyze_orders(file: UploadFile = File(...), min_support: float = 0.02,
                   min_confidence: float = 0.3, min_lift: float = 1.0,
                   _: User = Depends(current_user)):
    content = _read_upload(file)
    try:
        bundling.check_thresholds(min_support, min_confidence, min_lift)
        df = bundling.read_orders(content, file.filename or "")
        tx = bundling.build_transactions(df)
    except Exception as e:
        raise HTTPException(422, f"Không đọc được file đơn hàng: {e}")
    try:
        return bundling.mine_rules(tx, min_support, min_confidence, min_lift)
    except (ValueError, MemoryError) as e:
        raise HTTPException(422, f"Không phân tích được với ngưỡng này: {e}. Hãy tăng tần suất tối thiểu.")


@app.post("/api/bundling/benchmark")
def benchmark_algorithms(file: UploadFile = File(...),
                         supports: str = "0.1,0.05,0.02,0.01",
                         _: User = Depends(current_user)):
    content = _read_upload(file)
    try:
        sups = sorted({float(x) for x in supports.split(",") if x.strip()}, reverse=True)
        # Apriori bùng nổ thời gian/bộ nhớ khi support quá nhỏ nên đặt sàn 1%
        if not sups or any(not 0.01 <= x <= 1 for x in sups) or len(sups) > 8:
            raise ValueError("supports phải là 1-8 giá trị trong khoảng 0.01 đến 1")
        df = bundling.read_orders(content, file.filename or "")
        tx = bundling.build_transactions(df)
    except Exception as e:
        raise HTTPException(422, f"Không thể chạy so sánh: {e}")
    return bundling.benchmark(tx, sups)


class RuleIn(In):
    antecedents: list[str] = Field(min_length=1, max_length=20)
    consequents: list[str] = Field(min_length=1, max_length=20)
    support: float = Field(ge=0, le=1)
    confidence: float = Field(ge=0, le=1)
    lift: float = Field(ge=0)


class ExportIn(In):
    rules: list[RuleIn] = Field(max_length=5000)
    discount_pct: float = Field(0.05, ge=0, lt=1)


@app.post("/api/bundling/export")
def export_combos(body: ExportIn, _: User = Depends(current_user)):
    data = bundling.export_combos_xlsx([r.model_dump() for r in body.rules], body.discount_pct)
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="combo_goi_y.xlsx"'})


@app.delete("/api/fees/{fid}")
def delete_fee(fid: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = db.get(FeeRule, fid)
    if not row:
        raise HTTPException(404, "Không tìm thấy dòng phí")
    audit(db, admin, "fee.delete", f"{row.category}, hiệu lực {row.effective_date}: cố định {row.commission_rate:.1%}, "
          f"thanh toán {row.payment_rate:.1%}, Freeship {row.freeship_xtra_rate:.1%}, "
          f"Voucher {row.voucher_xtra_rate:.1%}, phí/đơn {row.fixed_fee:,.0f}đ")
    db.delete(row)
    db.commit()
    return {"ok": True}


# ---------- Pricing ----------
class PricingIn(In):
    category: str
    cost: float = Field(ge=0)
    shipping: float = Field(0, ge=0)            # phần shop chịu
    freeship_xtra: bool = False
    voucher_xtra: bool = False
    voucher_rate: float = Field(0, ge=0, lt=1)  # voucher shop
    target_margin: float = Field(0.1, ge=0, lt=1)
    return_rate: float = Field(0, ge=0, lt=1)
    return_cost: float = Field(0, ge=0)
    price: Optional[float] = Field(None, gt=0)  # nếu có: mô phỏng giá này
    fulfillment: str = Field("self", pattern="^(self|fbs)$")
    weight_g: float = Field(0, ge=0)
    length_cm: float = Field(0, ge=0)
    width_cm: float = Field(0, ge=0)
    height_cm: float = Field(0, ge=0)
    cover_days: float = Field(30, ge=1, le=365)  # số ngày bán mà lượng hàng gửi kho đủ dùng


@app.post("/api/pricing/simulate")
def simulate(body: PricingIn, _: User = Depends(current_user), db: Session = Depends(get_db)):
    rule = _latest_rule(db, body.category)
    if not rule:
        raise HTTPException(404, f"Chưa có bảng phí cho ngành hàng '{body.category}'")
    fees = pricing.FeeConfig(
        commission_rate=rule.commission_rate,
        payment_rate=rule.payment_rate,
        service_rate=(rule.freeship_xtra_rate if body.freeship_xtra else 0)
        + (rule.voucher_xtra_rate if body.voucher_xtra else 0),
        fixed_fee=rule.fixed_fee,
    )
    extra, fbs_detail = 0.0, None
    if body.fulfillment == "fbs":
        cfg = _latest_fbs(db)
        if not cfg:
            raise HTTPException(404, "Chưa có biểu phí FBS, hãy nhờ Admin cấu hình")
        vol = fbs.volume_m3(body.length_cm, body.width_cm, body.height_cm)
        fbs_detail = fbs.fbs_cost_per_unit(body.weight_g, vol, body.cover_days, _fbs_fees(cfg))
        extra = fbs_detail["total"]
    args = dict(voucher_rate=body.voucher_rate, extra=extra, return_rate=body.return_rate, return_cost=body.return_cost)
    try:
        be = pricing.breakeven_price(body.cost, body.shipping, fees, **args)
    except ValueError as e:
        raise HTTPException(422, str(e))
    # Biên mục tiêu quá cao chỉ làm mất giá đề xuất, không chặn việc thử một giá người bán tự nhập
    try:
        tp = pricing.target_price(body.cost, body.shipping, fees, body.target_margin, **args)
    except ValueError as e:
        if not body.price:
            raise HTTPException(422, f"{e}. Hãy giảm biên lợi nhuận mục tiêu hoặc nhập giá muốn thử.")
        tp = None
    price = body.price or tp
    result = pricing.simulate(price, body.cost, body.shipping, fees, body.voucher_rate,
                              body.return_rate, body.return_cost, body.target_margin, extra)
    return {"breakeven_price": round(be), "target_price": None if tp is None else round(tp),
            "fee_effective_date": rule.effective_date.isoformat(), "simulation": result,
            "fbs": fbs_detail}


# ---------- FBS ----------
class Tier(In):
    max_weight_g: float = Field(gt=0)
    fee: float = Field(ge=0)


class FbsConfigIn(In):
    tiers: list[Tier] = Field(min_length=1)
    extra_per_500g: float = Field(0, ge=0)
    storage_per_m3_day: float = Field(0, ge=0)
    long_term_after_days: int = Field(90, ge=1, le=730)
    long_term_per_m3_day: float = Field(0, ge=0)
    inbound_per_unit: float = Field(0, ge=0)
    effective_date: date = Field(default_factory=config.today_vn)
    note: str = ""


def _fbs_out(c: FbsConfig) -> dict:
    return {"id": c.id, "tiers": json.loads(c.tiers), "extra_per_500g": c.extra_per_500g,
            "storage_per_m3_day": c.storage_per_m3_day, "long_term_after_days": c.long_term_after_days,
            "long_term_per_m3_day": c.long_term_per_m3_day, "inbound_per_unit": c.inbound_per_unit,
            "effective_date": c.effective_date.isoformat(), "note": c.note}


def _latest_fbs(db: Session) -> Optional[FbsConfig]:
    return db.scalar(select(FbsConfig).where(FbsConfig.effective_date <= config.today_vn())
                     .order_by(FbsConfig.effective_date.desc(), FbsConfig.id.desc()))


def _fbs_fees(c: FbsConfig) -> fbs.FbsFees:
    return fbs.FbsFees(tiers=json.loads(c.tiers), extra_per_500g=c.extra_per_500g,
                       storage_per_m3_day=c.storage_per_m3_day, long_term_after_days=c.long_term_after_days,
                       long_term_per_m3_day=c.long_term_per_m3_day, inbound_per_unit=c.inbound_per_unit)


@app.get("/api/fbs/config")
def fbs_config(_: User = Depends(current_user), db: Session = Depends(get_db)):
    c = _latest_fbs(db)
    if not c:
        raise HTTPException(404, "Chưa có biểu phí FBS, hãy nhờ Admin cấu hình")
    return _fbs_out(c)


@app.get("/api/fbs/configs")
def fbs_configs(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    return [_fbs_out(c) for c in db.scalars(select(FbsConfig).order_by(FbsConfig.effective_date.desc(), FbsConfig.id.desc()))]


@app.post("/api/fbs/configs")
def add_fbs_config(body: FbsConfigIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if db.scalar(select(FbsConfig).where(FbsConfig.effective_date == body.effective_date)):
        raise HTTPException(409, f"Đã có biểu phí FBS hiệu lực ngày {body.effective_date:%d/%m/%Y}. Hãy chọn ngày khác hoặc xóa phiên bản cũ.")
    data = body.model_dump()
    data["tiers"] = json.dumps(sorted(data["tiers"], key=lambda t: t["max_weight_g"]))
    c = FbsConfig(**data)
    db.add(c)
    audit(db, admin, "fbs.add", f"Biểu phí FBS hiệu lực {c.effective_date}, {len(body.tiers)} bậc, "
          f"lưu kho {c.storage_per_m3_day:,.0f}đ/m³/ngày")
    db.commit()
    return {"id": c.id}


@app.delete("/api/fbs/configs/{cid}")
def delete_fbs_config(cid: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    c = db.get(FbsConfig, cid)
    if not c:
        raise HTTPException(404, "Không tìm thấy biểu phí")
    audit(db, admin, "fbs.delete", f"Biểu phí FBS hiệu lực {c.effective_date}")
    db.delete(c)
    db.commit()
    return {"ok": True}


class CompareIn(In):
    category: str
    price: float = Field(gt=0)
    cost: float = Field(ge=0)
    weight_g: float = Field(ge=0)
    length_cm: float = Field(ge=0)
    width_cm: float = Field(ge=0)
    height_cm: float = Field(ge=0)
    daily_sales: float = Field(gt=0)
    cover_days: float = Field(30, ge=1, le=365)
    freeship_xtra: bool = False
    voucher_xtra: bool = False
    self_ship_cost: float = Field(0, ge=0)
    self_pack_cost: float = Field(0, ge=0)
    fbs_ship_cost: float = Field(0, ge=0)
    fbs_uplift: float = Field(0, ge=0, le=5)


@app.post("/api/fbs/compare")
def fbs_compare(body: CompareIn, _: User = Depends(current_user), db: Session = Depends(get_db)):
    rule = _latest_rule(db, body.category)
    if not rule:
        raise HTTPException(404, f"Chưa có bảng phí cho ngành hàng '{body.category}'")
    cfg = _latest_fbs(db)
    if not cfg:
        raise HTTPException(404, "Chưa có biểu phí FBS, hãy nhờ Admin cấu hình")
    rate = rule.commission_rate + rule.payment_rate \
        + (rule.freeship_xtra_rate if body.freeship_xtra else 0) + (rule.voucher_xtra_rate if body.voucher_xtra else 0)
    if rate >= 1:
        raise HTTPException(422, f"Tổng phí sàn của ngành này là {rate:.0%}, không thể bán có lãi. Hãy báo Admin kiểm tra bảng phí.")
    vol = fbs.volume_m3(body.length_cm, body.width_cm, body.height_cm)
    res = fbs.compare(body.price, rate, rule.fixed_fee, body.cost, body.weight_g, vol, body.daily_sales,
                      body.cover_days, body.self_ship_cost, body.self_pack_cost, body.fbs_ship_cost,
                      body.fbs_uplift, _fbs_fees(cfg))
    res["fbs_fee_effective_date"] = cfg.effective_date.isoformat()
    return res


@app.post("/api/fbs/plan")
def fbs_plan(file: UploadFile = File(...), lead_time_days: float = 7, cover_days: float = 30,
                   service_level: float = 0.95, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not (0 <= lead_time_days <= 120 and 1 <= cover_days <= 365 and service_level in fbs.Z_SCORE):
        raise HTTPException(422, "Tham số không hợp lệ: thời gian nhập kho 0-120 ngày, số ngày đủ bán 1-365, mức phục vụ 0.9/0.95/0.98/0.99")
    content = _read_upload(file)
    try:
        df = bundling.read_orders(content, file.filename or "")
        # Danh mục sản phẩm lưu theo SKU, nên có cột SKU thì dùng SKU; không có mới dùng tên sản phẩm
        item_col = bundling._find_col(df, bundling.SKU_COLS) or bundling._find_col(df, bundling.ITEM_COLS)
        if not item_col:
            raise ValueError("Không tìm thấy cột tên sản phẩm hoặc SKU")
        table, n_days = fbs.daily_sales(df, item_col)
    except Exception as e:
        raise HTTPException(422, f"Không đọc được file đơn hàng: {e}")
    # Khớp không phân biệt hoa/thường, dấu cách thừa hay dạng Unicode của chữ có dấu
    key = lambda s: bundling.norm_text(s).casefold()
    catalog = {key(p.sku): {"length_cm": p.length_cm, "width_cm": p.width_cm, "height_cm": p.height_cm,
                            "stock": p.stock_fbs, "name": p.name}
               for p in db.scalars(select(Product).where(Product.user_id == user.id))}
    prods = {col: catalog[key(col)] for col in table.columns if key(col) in catalog}
    cfg = _latest_fbs(db)
    rows = fbs.plan_inventory(table, lead_time_days, cover_days, service_level,
                              stock={k: v["stock"] for k, v in prods.items()}, products=prods,
                              fees=_fbs_fees(cfg) if cfg else None)
    for r in rows:
        r["in_catalog"] = r["sku"] in prods
        r["name"] = prods[r["sku"]]["name"] if r["in_catalog"] else None
    return {"n_days": n_days, "item_column": str(item_col),
            "start": table.index.min().date().isoformat(), "end": table.index.max().date().isoformat(),
            "long_term_after_days": cfg.long_term_after_days if cfg else None, "rows": rows}


# ---------- Products ----------
class ProductIn(In):
    sku: str = Field(min_length=1, max_length=255)
    name: str = Field(min_length=1, max_length=255)
    cost: float = Field(0, ge=0)
    price: float = Field(0, ge=0)
    weight_g: float = Field(0, ge=0)
    length_cm: float = Field(0, ge=0)
    width_cm: float = Field(0, ge=0)
    height_cm: float = Field(0, ge=0)
    stock_fbs: float = Field(0, ge=0)


def _prod_out(p: Product) -> dict:
    return {c.name: getattr(p, c.name) for c in Product.__table__.columns if c.name != "user_id"}


@app.get("/api/products")
def list_products(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return [_prod_out(p) for p in db.scalars(select(Product).where(Product.user_id == user.id).order_by(Product.sku))]


def _own_product(db: Session, user: User, pid: int) -> Product:
    p = db.get(Product, pid)
    if not p or p.user_id != user.id:
        raise HTTPException(404, "Không tìm thấy sản phẩm")
    return p


def _check_sku(db: Session, user: User, sku: str, exclude: Optional[int] = None):
    q = select(Product).where(Product.user_id == user.id, Product.sku == sku)
    if exclude:
        q = q.where(Product.id != exclude)
    if db.scalar(q):
        raise HTTPException(409, f"SKU '{sku}' đã có trong danh mục")


@app.post("/api/products")
def create_product(body: ProductIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _check_sku(db, user, body.sku)
    p = Product(user_id=user.id, **body.model_dump())
    db.add(p)
    db.commit()
    return _prod_out(p)


@app.put("/api/products/{pid}")
def update_product(pid: int, body: ProductIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = _own_product(db, user, pid)
    _check_sku(db, user, body.sku, exclude=pid)
    for k, v in body.model_dump().items():
        setattr(p, k, v)
    db.commit()
    return _prod_out(p)


@app.delete("/api/products/{pid}")
def delete_product(pid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(_own_product(db, user, pid))
    db.commit()
    return {"ok": True}


# ---------- Admin: tổng quan, người dùng, nhật ký ----------
@app.get("/api/admin/stats")
def admin_stats(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    def count(model, *where):
        return db.scalar(select(func.count()).select_from(model).where(*where)) or 0
    by_cat = db.execute(select(Shop.category, func.count()).group_by(Shop.category).order_by(func.count().desc())).all()
    return {
        "sellers": count(User, User.role == "seller"), "admins": count(User, User.role == "admin"),
        "locked": count(User, User.is_active.is_(False)),
        "shops": count(Shop), "fbs_shops": count(Shop, Shop.uses_fbs.is_(True)),
        "products": count(Product),
        "saved_pricing": count(SavedItem, SavedItem.kind == "pricing"),
        "saved_listing": count(SavedItem, SavedItem.kind == "listing"),
        "categories": len({c for c in db.scalars(select(FeeRule.category))}),
        "keywords": count(BannedKeyword),
        "shops_by_category": [{"category": c, "count": n} for c, n in by_cat],
    }


@app.get("/api/admin/users")
def admin_users(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    shops = {s.owner_id: s for s in db.scalars(select(Shop).order_by(Shop.id.desc()))}
    saved = dict(db.execute(select(SavedItem.user_id, func.count()).group_by(SavedItem.user_id)).all())
    return [{"id": u.id, "email": u.email, "role": u.role, "is_active": u.is_active,
             "created_at": _iso_utc(u.created_at),
             "shop": shops[u.id].name if u.id in shops else None,
             "category": shops[u.id].category if u.id in shops else None,
             "saved": saved.get(u.id, 0)}
            for u in db.scalars(select(User).order_by(User.id))]


class UserPatch(In):
    role: Optional[str] = Field(None, pattern="^(seller|admin)$")
    is_active: Optional[bool] = None


@app.put("/api/admin/users/{uid}")
def admin_update_user(uid: int, body: UserPatch, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if not u:
        raise HTTPException(404, "Không tìm thấy người dùng")
    if u.id == admin.id:
        raise HTTPException(400, "Bạn không thể tự đổi quyền hoặc khóa tài khoản của chính mình")
    if body.role and body.role != u.role:
        audit(db, admin, "user.role", f"{u.email}: {u.role} → {body.role}")
        u.role = body.role
    if body.is_active is not None and body.is_active != u.is_active:
        audit(db, admin, "user.lock" if not body.is_active else "user.unlock", u.email)
        u.is_active = body.is_active
    db.commit()
    return {"ok": True}


@app.get("/api/admin/audit")
def admin_audit(limit: int = 100, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(max(1, min(limit, 500))))
    return [{"id": r.id, "actor": r.actor_email, "action": r.action, "detail": r.detail,
             "created_at": _iso_utc(r.created_at)} for r in rows]
