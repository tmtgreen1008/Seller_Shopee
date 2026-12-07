import json
from datetime import date
from typing import Optional

from fastapi import Depends, FastAPI, File, HTTPException, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import bundling, listing, pricing
from .db import Base, engine, get_db
from .models import BannedKeyword, FeeRule, SavedItem, Shop, User
from .security import (create_token, current_user, hash_password,
                       require_admin, verify_password)

Base.metadata.create_all(engine)

app = FastAPI(title="Shopee Launchpad API")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"],
                   allow_methods=["*"], allow_headers=["*"])


# ---------- Auth ----------
class RegisterIn(BaseModel):
    email: str
    password: str = Field(min_length=6)


@app.post("/api/auth/register")
def register(body: RegisterIn, db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.email == body.email)):
        raise HTTPException(409, "Email đã tồn tại")
    user = User(email=body.email, password_hash=hash_password(body.password),
                experience_level="unset")
    db.add(user)
    db.commit()
    return {"id": user.id, "email": user.email}


@app.post("/api/auth/login")
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == form.username))
    if not user or not verify_password(form.password, user.password_hash):
        raise HTTPException(401, "Sai email hoặc mật khẩu")
    return {"access_token": create_token(user), "token_type": "bearer", "role": user.role}


# ---------- Me ----------
class ShopIn(BaseModel):
    name: str
    category: str
    freeship_xtra: bool = False
    voucher_xtra: bool = False


def _me(user: User, db: Session) -> dict:
    shop = db.scalar(select(Shop).where(Shop.owner_id == user.id).order_by(Shop.id))
    return {"id": user.id, "email": user.email, "role": user.role,
            "experience_level": user.experience_level,
            "onboarded": user.role == "admin" or (user.experience_level != "unset" and shop is not None),
            "shop": None if not shop else {
                "id": shop.id, "name": shop.name, "category": shop.category,
                "freeship_xtra": shop.freeship_xtra, "voucher_xtra": shop.voucher_xtra}}


@app.get("/api/me")
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _me(user, db)


class OnboardIn(BaseModel):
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
class SaveIn(BaseModel):
    kind: str = Field(pattern="^(pricing|listing)$")
    title: str = Field(min_length=1, max_length=255)
    payload: dict


@app.get("/api/history")
def history(kind: Optional[str] = None, limit: int = 20,
            user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = select(SavedItem).where(SavedItem.user_id == user.id)
    if kind:
        q = q.where(SavedItem.kind == kind)
    rows = db.scalars(q.order_by(SavedItem.id.desc()).limit(min(limit, 100))).all()
    return [{"id": r.id, "kind": r.kind, "title": r.title, "payload": json.loads(r.payload),
             "created_at": r.created_at.isoformat()} for r in rows]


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
    return [{"id": s.id, "name": s.name, "category": s.category,
             "freeship_xtra": s.freeship_xtra, "voucher_xtra": s.voucher_xtra} for s in rows]


# ---------- Fee rules (Admin) ----------
class FeeRuleIn(BaseModel):
    category: str
    commission_rate: float = Field(ge=0, lt=1)
    payment_rate: float = Field(0.05, ge=0, lt=1)
    freeship_xtra_rate: float = Field(0, ge=0, lt=1)
    voucher_xtra_rate: float = Field(0, ge=0, lt=1)
    fixed_fee: float = Field(0, ge=0)
    effective_date: date = Field(default_factory=date.today)
    note: str = ""


def _latest_rule(db: Session, category: str) -> Optional[FeeRule]:
    return db.scalar(select(FeeRule).where(FeeRule.category == category,
                                           FeeRule.effective_date <= date.today())
                     .order_by(FeeRule.effective_date.desc(), FeeRule.id.desc()))


@app.get("/api/fees")
def list_fees(_: User = Depends(current_user), db: Session = Depends(get_db)):
    return [{c.name: getattr(r, c.name) for c in FeeRule.__table__.columns}
            for r in db.scalars(select(FeeRule).order_by(FeeRule.category, FeeRule.effective_date.desc()))]


@app.post("/api/fees")
def add_fee(body: FeeRuleIn, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    rule = FeeRule(**body.model_dump())
    db.add(rule)
    db.commit()
    return {"id": rule.id}


# ---------- Guided Listing & Compliance ----------
class ListingIn(BaseModel):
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


class CheckIn(BaseModel):
    text: str


@app.post("/api/compliance/check")
def check_text(body: CheckIn, _: User = Depends(current_user), db: Session = Depends(get_db)):
    return {"issues": listing.compliance_check(body.text, _banned(db))}


class BannedIn(BaseModel):
    keyword: str = Field(min_length=1)
    severity: str = Field("medium", pattern="^(low|medium|high)$")
    reason: str = ""


@app.get("/api/compliance/keywords")
def list_banned(_: User = Depends(current_user), db: Session = Depends(get_db)):
    return [{"id": b.id, "keyword": b.keyword, "severity": b.severity, "reason": b.reason}
            for b in db.scalars(select(BannedKeyword).order_by(BannedKeyword.keyword))]


@app.delete("/api/compliance/keywords/{kid}")
def delete_banned(kid: int, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = db.get(BannedKeyword, kid)
    if not row:
        raise HTTPException(404, "Không tìm thấy từ khóa")
    db.delete(row)
    db.commit()
    return {"ok": True}


@app.post("/api/compliance/keywords")
def add_banned(body: BannedIn, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    if db.scalar(select(BannedKeyword).where(BannedKeyword.keyword == body.keyword)):
        raise HTTPException(409, "Từ khóa đã tồn tại")
    db.add(BannedKeyword(**body.model_dump()))
    db.commit()
    return {"ok": True}


# ---------- Smart Bundling ----------
@app.post("/api/bundling/analyze")
async def analyze_orders(file: UploadFile = File(...), min_support: float = 0.02,
                         min_confidence: float = 0.3, min_lift: float = 1.0,
                         _: User = Depends(current_user)):
    content = await file.read()
    try:
        df = bundling.read_orders(content, file.filename or "")
        tx = bundling.build_transactions(df)
    except Exception as e:
        raise HTTPException(422, f"Không đọc được file đơn hàng: {e}")
    return bundling.mine_rules(tx, min_support, min_confidence, min_lift)


@app.post("/api/bundling/benchmark")
async def benchmark_algorithms(file: UploadFile = File(...),
                               supports: str = "0.1,0.05,0.02,0.01",
                               _: User = Depends(current_user)):
    try:
        sups = sorted({float(x) for x in supports.split(",") if x.strip()}, reverse=True)
        if not sups or any(not 0 < x <= 1 for x in sups) or len(sups) > 8:
            raise ValueError("supports phải là 1-8 giá trị trong (0, 1]")
        df = bundling.read_orders(await file.read(), file.filename or "")
        tx = bundling.build_transactions(df)
    except Exception as e:
        raise HTTPException(422, f"Không thể chạy so sánh: {e}")
    return bundling.benchmark(tx, sups)


class ExportIn(BaseModel):
    rules: list[dict]
    discount_pct: float = Field(0.05, ge=0, lt=1)


@app.post("/api/bundling/export")
def export_combos(body: ExportIn, _: User = Depends(current_user)):
    data = bundling.export_combos_xlsx(body.rules, body.discount_pct)
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="combo_goi_y.xlsx"'})


@app.delete("/api/fees/{fid}")
def delete_fee(fid: int, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = db.get(FeeRule, fid)
    if not row:
        raise HTTPException(404, "Không tìm thấy dòng phí")
    db.delete(row)
    db.commit()
    return {"ok": True}


# ---------- Pricing ----------
class PricingIn(BaseModel):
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
    try:
        be = pricing.breakeven_price(body.cost, body.shipping, fees, body.voucher_rate)
        tp = pricing.target_price(body.cost, body.shipping, fees, body.target_margin, body.voucher_rate)
    except ValueError as e:
        raise HTTPException(422, str(e))
    price = body.price or tp
    result = pricing.simulate(price, body.cost, body.shipping, fees, body.voucher_rate,
                              body.return_rate, body.return_cost, body.target_margin)
    return {"breakeven_price": round(be), "target_price": round(tp),
            "fee_effective_date": rule.effective_date.isoformat(), "simulation": result}
