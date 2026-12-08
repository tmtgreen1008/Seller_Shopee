"""Kiểm thử cho các lỗi tìm được khi review (nhóm 1: sai kết quả, nhóm 2: ổn định và bảo mật)."""
import io
import os, sys, pathlib, tempfile, unicodedata
os.environ.setdefault("DATABASE_URL", f"sqlite:///{tempfile.mkdtemp()}/t.db")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app import bundling, config, fbs, listing, main
from app.db import SessionLocal
from app.main import app
from app.models import User
from app.pricing import FeeConfig, breakeven_price, simulate, target_price
from app.security import hash_password

c = TestClient(app, raise_server_exceptions=False)
FEES = FeeConfig(0.1, 0.05, 0.06, 3000)


def _user(email, role="seller"):
    with SessionLocal() as db:
        db.add(User(email=email, password_hash=hash_password("secret123"), role=role, experience_level="beginner"))
        db.commit()
    t = c.post("/api/auth/login", data={"username": email, "password": "secret123"}).json()["access_token"]
    return {"Authorization": f"Bearer {t}"}


@pytest.fixture(scope="module")
def admin():
    h = _user("rv-admin@x.vn", "admin")
    c.post("/api/fees", headers=h, json={"category": "RV ngành", "commission_rate": 0.1, "payment_rate": 0.05,
                                         "fixed_fee": 3000, "effective_date": "2026-01-01"})
    c.post("/api/fbs/configs", headers=h, json={"tiers": [{"max_weight_g": 500, "fee": 4000}], "extra_per_500g": 1000,
                                                "storage_per_m3_day": 15000, "effective_date": "2020-01-01"})
    return h


@pytest.fixture(scope="module")
def seller(admin):
    return _user("rv-seller@x.vn")


# ---------------- Nhóm 1: định giá ----------------
def test_exact_breakeven_is_not_red():
    p = breakeven_price(100000, 0, FEES, 0.03)
    assert simulate(p, 100000, 0, FEES, 0.03, target_margin=0)["status"] == "green"
    assert simulate(p, 100000, 0, FEES, 0.03)["status"] == "yellow"  # hòa vốn: có mục tiêu thì vàng, không đỏ


def test_target_and_breakeven_account_for_returns():
    args = dict(voucher_rate=0, return_rate=0.05, return_cost=20000)
    tp = target_price(50000, 5000, FEES, 0.1, **args)
    sim = simulate(tp, 50000, 5000, FEES, 0, 0.05, 20000, target_margin=0.1)
    assert sim["status"] == "green" and sim["expected_margin"] == pytest.approx(0.1, abs=1e-4)
    be = breakeven_price(50000, 5000, FEES, **args)
    assert abs(simulate(be, 50000, 5000, FEES, 0, 0.05, 20000)["expected_profit"]) <= 1


def test_simulation_still_works_when_target_margin_unreachable(seller):
    body = {"category": "RV ngành", "cost": 50000, "target_margin": 0.9}
    assert c.post("/api/pricing/simulate", headers=seller, json=body).status_code == 422
    r = c.post("/api/pricing/simulate", headers=seller, json={**body, "price": 120000})
    assert r.status_code == 200 and r.json()["target_price"] is None and r.json()["simulation"]["price"] == 120000


# ---------------- Nhóm 1: FBS ----------------
def test_breakeven_uplift_never_negative():
    res = fbs.compare(100000, 0.15, 3000, 70000, 300, 0.001, 10, 30, 20000, 2000, 0, 0,
                      fbs.FbsFees(tiers=[{"max_weight_g": 500, "fee": 4000}]))
    assert res["self"]["profit_per_order"] < 0 < res["fbs"]["profit_per_order"]
    assert res["breakeven_uplift"] == 0


def test_send_qty_covers_lead_time_demand():
    days = pd.date_range("2026-11-01", periods=20, freq="D")
    table = pd.DataFrame({"A": [10] * 20}, index=days)
    row = fbs.plan_inventory(table, lead_time_days=14, cover_days=30, service_level=0.95, stock={"A": 100})[0]
    # bán 10/ngày: 14 ngày chờ dùng hết 140, cần 300 cho 30 ngày sau khi về -> gửi 340
    assert row["send_qty"] == 340 and row["days_of_stock_after"] == 30


def test_parse_dates_mixed_formats():
    s = fbs.parse_dates(pd.Series(["02/11/2026", "02/11/2026 14:30", "02-11-2026", "2026-11-02"]))
    assert list(s.dt.strftime("%Y-%m-%d")) == ["2026-11-02"] * 4


def test_plan_matches_catalog_by_sku(seller):
    c.post("/api/products", headers=seller, json={"sku": "AT01", "name": "Áo thun trắng", "stock_fbs": 500,
                                                  "length_cm": 30, "width_cm": 20, "height_cm": 2})
    csv = "Mã đơn hàng,Ngày đặt hàng,Tên sản phẩm,SKU sản phẩm,Số lượng\n" + "".join(
        f"D{i},2026-11-{i:02d},Áo thun trắng,at01,3\n" for i in range(1, 21))
    r = c.post("/api/fbs/plan", headers=seller, files={"file": ("o.csv", csv.encode())})
    assert r.status_code == 200, r.text
    row = r.json()["rows"][0]
    assert row["in_catalog"] and row["on_hand"] == 500 and row["send_qty"] == 0 and row["name"] == "Áo thun trắng"
    assert row["storage_cost_month"] is not None


# ---------------- Nhóm 1: combo và niêm yết ----------------
def test_transactions_normalize_unicode_space_and_case():
    nfd = unicodedata.normalize("NFD", "Áo thun")
    df = pd.DataFrame({unicodedata.normalize("NFD", "Mã đơn hàng"): [1, 1, 2, 2],
                       "Tên sản phẩm": ["Áo thun", nfd, "Áo  thun", "áo thun"]})
    assert bundling.build_transactions(df) == [["Áo thun"], ["Áo thun"]]


def test_export_blocks_formula_injection():
    rules = [{"antecedents": ['=HYPERLINK("http://x","y")'], "consequents": ["B"], "support": 0.1,
              "confidence": 0.5, "lift": 2}]
    ws = load_workbook(io.BytesIO(bundling.export_combos_xlsx(rules))).active
    assert ws["A2"].data_type == "s" and ws["A2"].value.startswith("'=")


def test_title_keeps_word_that_fits_exactly():
    t = listing.build_title({"brand": "A" * 59, "product_type": "B" * 60, "feature": "CCCC"})
    assert t["length"] == 120 and t["truncated"]


@pytest.mark.parametrize("text", ["Gọi 0912 345 678", "sđt 0912.345.678", "+84 912345678", "zalo.me/abc", "bit.ly/xyz"])
def test_compliance_catches_contact_variants(text):
    assert listing.compliance_check(text, [])


def test_compliance_keyword_with_extra_space():
    banned = [{"keyword": "hàng giả", "severity": "high", "reason": "r"}]
    assert listing.compliance_check("Không bán hàng  giả", banned)
    assert not listing.compliance_check("Size 36 37 38 39 40 41", [])  # dãy số size không bị coi là SĐT


# ---------------- Nhóm 2: API ----------------
def test_infinity_rejected_and_list_still_works(seller, admin):
    raw = {"headers": {"Content-Type": "application/json"}}
    r = c.post("/api/products", content='{"sku":"INF","name":"x","cost":Infinity}', headers={**seller, **raw["headers"]})
    assert r.status_code == 422 and c.get("/api/products", headers=seller).status_code == 200
    r = c.post("/api/fees", content='{"category":"Inf","commission_rate":0.1,"fixed_fee":Infinity}',
               headers={**admin, **raw["headers"]})
    assert r.status_code == 422 and c.get("/api/fees", headers=seller).status_code == 200


def test_whitespace_only_values_rejected(seller):
    assert c.post("/api/products", headers=seller, json={"sku": "   ", "name": "x"}).status_code == 422
    assert c.put("/api/me/onboarding", headers=seller,
                 json={"experience_level": "beginner", "shop": {"name": "  ", "category": "RV ngành"}}).status_code == 422


def test_bad_mining_params_give_422_not_500(seller):
    f = {"file": ("o.csv", "Mã đơn hàng,Tên sản phẩm\n1,A\n1,B\n2,A\n".encode())}
    for q in ("min_support=0", "min_support=2", "min_confidence=-1"):
        assert c.post(f"/api/bundling/analyze?{q}", headers=seller, files=f).status_code == 422
    assert c.post("/api/bundling/benchmark?supports=0.001", headers=seller, files=f).status_code == 422
    assert c.post("/api/bundling/export", headers=seller, json={"rules": [{"x": 1}]}).status_code == 422


def test_upload_limits(seller, monkeypatch):
    f = lambda name, data: {"file": (name, data)}
    assert c.post("/api/bundling/analyze", headers=seller, files=f("o.txt", b"a")).status_code == 422
    monkeypatch.setattr(main, "MAX_UPLOAD_MB", 0.001)
    assert c.post("/api/bundling/analyze", headers=seller, files=f("o.csv", b"x" * 5000)).status_code == 413


def test_csv_semicolon_and_utf16():
    text = "Mã đơn hàng;Tên sản phẩm\n1;Áo\n1;Quần\n"
    for data in (text.encode("utf-8-sig"), text.encode("utf-16")):
        assert bundling.build_transactions(bundling.read_orders(data, "o.csv")) == [["Quần", "Áo"]]


def test_email_case_insensitive():
    assert c.post("/api/auth/register", json={"email": "Hoa@X.vn", "password": "matkhau123"}).status_code == 200
    assert c.post("/api/auth/register", json={"email": "hoa@x.vn", "password": "matkhau123"}).status_code == 409
    assert c.post("/api/auth/login", data={"username": "HOA@x.VN", "password": "matkhau123"}).status_code == 200


def test_attacker_cannot_lock_owner_from_another_ip():
    c.post("/api/auth/register", json={"email": "owner@x.vn", "password": "matkhau123"})
    attacker = TestClient(app, client=("10.0.0.66", 1234))
    for _ in range(5):
        attacker.post("/api/auth/login", data={"username": "owner@x.vn", "password": "sai"})
    assert attacker.post("/api/auth/login", data={"username": "owner@x.vn", "password": "matkhau123"}).status_code == 429
    owner = TestClient(app, client=("10.0.0.7", 1234))
    assert owner.post("/api/auth/login", data={"username": "owner@x.vn", "password": "matkhau123"}).status_code == 200


def test_fee_rates_must_total_below_100(admin):
    body = {"category": "Quá phí", "commission_rate": 0.6, "payment_rate": 0.5}
    assert c.post("/api/fees", headers=admin, json=body).status_code == 422


def test_history_limit_validated(seller):
    assert c.get("/api/history?limit=-1", headers=seller).status_code == 422
    assert c.post("/api/history", headers=seller,
                  json={"kind": "pricing", "title": "t", "payload": {"x": "a" * 200_000}}).status_code == 422


def test_today_is_vietnam_time(monkeypatch):
    import datetime as dt
    class Fake(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return dt.datetime(2026, 12, 7, 20, 30, tzinfo=dt.timezone.utc).astimezone(tz)  # 03:30 ngày 8 giờ VN
    monkeypatch.setattr(config, "datetime", Fake)
    assert config.today_vn() == dt.date(2026, 12, 8)
