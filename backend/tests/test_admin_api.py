import os, sys, pathlib, tempfile
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/t.db"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from app.main import app
from app.db import SessionLocal
from app.models import User
from app.security import hash_password

c = TestClient(app)


def _login(email, role):
    with SessionLocal() as db:
        db.add(User(email=email, password_hash=hash_password("secret123"), role=role))
        db.commit()
    t = c.post("/api/auth/login", data={"username": email, "password": "secret123"}).json()["access_token"]
    return {"Authorization": f"Bearer {t}"}


def test_seller_cannot_manage_but_admin_can():
    seller, admin = _login("s@x.vn", "seller"), _login("a@x.vn", "admin")
    body = {"keyword": "test-kw", "severity": "low", "reason": "r"}
    assert c.post("/api/compliance/keywords", json=body, headers=seller).status_code == 403
    assert c.post("/api/compliance/keywords", json=body, headers=admin).status_code == 200
    kid = c.get("/api/compliance/keywords", headers=admin).json()[0]["id"]
    assert c.delete(f"/api/compliance/keywords/{kid}", headers=seller).status_code == 403
    assert c.delete(f"/api/compliance/keywords/{kid}", headers=admin).status_code == 200
    assert c.get("/api/compliance/keywords", headers=admin).json() == []


def test_fee_add_and_delete():
    admin = _login("a2@x.vn", "admin")
    fee = {"category": "Test", "commission_rate": 0.1}
    assert c.post("/api/fees", json=fee, headers=admin).status_code == 200
    fid = c.get("/api/fees", headers=admin).json()[0]["id"]
    assert c.delete(f"/api/fees/{fid}", headers=admin).status_code == 200
    assert c.delete(f"/api/fees/{fid}", headers=admin).status_code == 404


def test_onboarding_and_history_flow():
    h = _login("n@x.vn", "seller")
    me = c.get("/api/me", headers=h).json()
    assert me["onboarded"] is False and me["shop"] is None
    body = {"experience_level": "beginner",
            "shop": {"name": "Shop A", "category": "Đồ chơi", "freeship_xtra": True, "voucher_xtra": False}}
    me = c.put("/api/me/onboarding", json=body, headers=h).json()
    assert me["onboarded"] is True and me["shop"]["freeship_xtra"] is True
    body["shop"]["name"] = "Shop B"
    assert c.put("/api/me/onboarding", json=body, headers=h).json()["shop"]["name"] == "Shop B"

    sid = c.post("/api/history", json={"kind": "pricing", "title": "Áo thun", "payload": {"price": 1}}, headers=h).json()["id"]
    items = c.get("/api/history?kind=pricing", headers=h).json()
    assert items[0]["payload"] == {"price": 1}
    other = _login("o@x.vn", "seller")
    assert c.delete(f"/api/history/{sid}", headers=other).status_code == 404  # không xóa được của người khác
    assert c.delete(f"/api/history/{sid}", headers=h).status_code == 200
    assert c.post("/api/history", json={"kind": "x", "title": "t", "payload": {}}, headers=h).status_code == 422


def test_fbs_endpoints_and_product_isolation():
    import io
    admin, seller, other = _login("fa@x.vn", "admin"), _login("fs@x.vn", "seller"), _login("fo@x.vn", "seller")
    c.post("/api/fees", json={"category": "FBSCat", "commission_rate": 0.08, "fixed_fee": 3000}, headers=admin)
    cfg = {"tiers": [{"max_weight_g": 500, "fee": 8000}], "storage_per_m3_day": 5000, "inbound_per_unit": 500}
    assert c.post("/api/fbs/configs", json=cfg, headers=seller).status_code == 403
    assert c.post("/api/fbs/configs", json=cfg, headers=admin).status_code == 200
    assert c.get("/api/fbs/config", headers=seller).json()["tiers"][0]["fee"] == 8000

    base = {"category": "FBSCat", "cost": 50000, "shipping": 0, "target_margin": 0.1}
    self_ = c.post("/api/pricing/simulate", json=base, headers=seller).json()
    f = c.post("/api/pricing/simulate", json={**base, "fulfillment": "fbs", "weight_g": 300,
                                              "length_cm": 20, "width_cm": 10, "height_cm": 5}, headers=seller).json()
    assert f["fbs"]["fulfillment"] == 8000 and f["simulation"]["breakdown"]["fbs"] == round(f["fbs"]["total"])
    assert f["breakeven_price"] > self_["breakeven_price"]

    cmp = c.post("/api/fbs/compare", json={"category": "FBSCat", "price": 100000, "cost": 50000, "weight_g": 300,
                                           "length_cm": 20, "width_cm": 10, "height_cm": 5, "daily_sales": 10,
                                           "self_pack_cost": 12000}, headers=seller)
    assert cmp.status_code == 200 and cmp.json()["better"] in ("fbs", "self", "equal")

    p = c.post("/api/products", json={"sku": "A", "name": "Áo", "length_cm": 20, "width_cm": 10, "height_cm": 5,
                                      "stock_fbs": 100}, headers=seller).json()
    assert c.post("/api/products", json={"sku": "A", "name": "Trùng"}, headers=seller).status_code == 409
    assert c.put(f"/api/products/{p['id']}", json={"sku": "A", "name": "Áo"}, headers=other).status_code == 404
    assert c.get("/api/products", headers=other).json() == []

    csv = "Ngày đặt hàng,Tên sản phẩm,Số lượng\n" + "\n".join(f"2026-11-{d:02d},A,2" for d in range(1, 11))
    r = c.post("/api/fbs/plan?lead_time_days=4&cover_days=30", files={"file": ("o.csv", csv.encode(), "text/csv")}, headers=seller)
    row = r.json()["rows"][0]
    assert r.status_code == 200 and row["sku"] == "A" and row["on_hand"] == 100 and row["in_catalog"] is True
    assert row["storage_cost_month"] is not None
    bad = c.post("/api/fbs/plan", files={"file": ("o.csv", b"Ten san pham\nA", "text/csv")}, headers=seller)
    assert bad.status_code == 422


def test_admin_users_stats_audit_and_constraints():
    admin, seller = _login("ua@x.vn", "admin"), _login("us@x.vn", "seller")
    assert c.get("/api/admin/users", headers=seller).status_code == 403
    users = c.get("/api/admin/users", headers=admin).json()
    me_id = next(u["id"] for u in users if u["email"] == "ua@x.vn")
    sid = next(u["id"] for u in users if u["email"] == "us@x.vn")
    assert c.put(f"/api/admin/users/{me_id}", json={"is_active": False}, headers=admin).status_code == 400

    # khóa: token cũ bị từ chối và không đăng nhập lại được
    assert c.put(f"/api/admin/users/{sid}", json={"is_active": False}, headers=admin).status_code == 200
    assert c.get("/api/me", headers=seller).status_code == 401
    assert c.post("/api/auth/login", data={"username": "us@x.vn", "password": "secret123"}).status_code == 403
    assert c.put(f"/api/admin/users/{sid}", json={"is_active": True, "role": "admin"}, headers=admin).status_code == 200
    assert c.get("/api/admin/stats", headers=seller).status_code == 200  # token cũ dùng lại được, nay là admin

    # ràng buộc phí: chuẩn hóa tên ngành, chặn trùng ngành + ngày, đánh dấu dòng đang áp dụng
    f = {"category": "  Ngành   Thử ", "commission_rate": 0.1, "effective_date": "2026-01-01"}
    assert c.post("/api/fees", json=f, headers=admin).status_code == 200
    assert c.post("/api/fees", json={**f, "category": "Ngành Thử"}, headers=admin).status_code == 409
    assert c.post("/api/fees", json={**f, "category": "Ngành Thử", "effective_date": "2026-06-01"}, headers=admin).status_code == 200
    assert c.post("/api/fees", json={**f, "category": "Ngành Thử", "effective_date": "2999-01-01"}, headers=admin).status_code == 200
    states = {r["effective_date"]: r["state"] for r in c.get("/api/fees", headers=admin).json() if r["category"] == "Ngành Thử"}
    assert states == {"2999-01-01": "upcoming", "2026-06-01": "active", "2026-01-01": "history"}

    cfg = {"tiers": [{"max_weight_g": 500, "fee": 8000}], "effective_date": "2026-02-02"}
    assert c.post("/api/fbs/configs", json=cfg, headers=admin).status_code == 200
    assert c.post("/api/fbs/configs", json=cfg, headers=admin).status_code == 409

    # từ khóa: sửa, trùng không phân biệt hoa thường, nhập hàng loạt
    c.post("/api/compliance/keywords", json={"keyword": "Từ A"}, headers=admin)
    assert c.post("/api/compliance/keywords", json={"keyword": "từ a"}, headers=admin).status_code == 409
    kid = next(k["id"] for k in c.get("/api/compliance/keywords", headers=admin).json() if k["keyword"] == "Từ A")
    assert c.put(f"/api/compliance/keywords/{kid}", json={"keyword": "Từ B", "severity": "high"}, headers=admin).status_code == 200
    r = c.post("/api/compliance/keywords/bulk", json={"text": "từ b, nặng\nmới 1, nhẹ, lý do, có phẩy\nmới 2\n\nmới 3, sai-mức"}, headers=admin).json()
    assert r["added"] == 2 and r["skipped"] == 1 and len(r["errors"]) == 1
    kws = {k["keyword"]: k for k in c.get("/api/compliance/keywords", headers=admin).json()}
    assert kws["mới 1"]["severity"] == "low" and kws["mới 1"]["reason"] == "lý do, có phẩy"

    actions = [a["action"] for a in c.get("/api/admin/audit", headers=admin).json()]
    for a in ("user.lock", "user.unlock", "user.role", "fee.add", "fbs.add", "keyword.update", "keyword.bulk"):
        assert a in actions
    st = c.get("/api/admin/stats", headers=admin).json()
    assert st["admins"] >= 2 and st["keywords"] >= 3


def test_change_password_invalidates_old_token():
    h = _login("pw@x.vn", "seller")
    assert c.put("/api/me/password", json={"current_password": "sai", "new_password": "matkhau-moi-1"}, headers=h).status_code == 400
    assert c.put("/api/me/password", json={"current_password": "secret123", "new_password": "ngan"}, headers=h).status_code == 422
    r = c.put("/api/me/password", json={"current_password": "secret123", "new_password": "matkhau-moi-1"}, headers=h)
    assert r.status_code == 200
    assert c.get("/api/me", headers=h).status_code == 401  # token cũ hết hiệu lực
    assert c.get("/api/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"}).status_code == 200
    assert c.post("/api/auth/login", data={"username": "pw@x.vn", "password": "secret123"}).status_code == 401
    assert c.post("/api/auth/login", data={"username": "pw@x.vn", "password": "matkhau-moi-1"}).status_code == 200


def test_admin_password_needs_12_chars():
    h = _login("pwadmin@x.vn", "admin")
    assert c.put("/api/me/password", json={"current_password": "secret123", "new_password": "chin-ky-tu"}, headers=h).status_code == 400
    assert c.put("/api/me/password", json={"current_password": "secret123", "new_password": "muoi-hai-ky-tu-tro-len"}, headers=h).status_code == 200


def test_login_throttled_after_repeated_failures():
    _login("brute@x.vn", "seller")
    bad = {"username": "brute@x.vn", "password": "sai-mat-khau"}
    assert [c.post("/api/auth/login", data=bad).status_code for _ in range(5)] == [401] * 5
    assert c.post("/api/auth/login", data=bad).status_code == 429
    # đúng mật khẩu cũng bị chặn trong thời gian tạm khóa
    assert c.post("/api/auth/login", data={"username": "brute@x.vn", "password": "secret123"}).status_code == 429


def test_register_rejects_weak_password_and_bad_email():
    assert c.post("/api/auth/register", json={"email": "new@x.vn", "password": "1234567"}).status_code == 422
    assert c.post("/api/auth/register", json={"email": "khong-phai-email", "password": "du-dai-12345"}).status_code == 422
    assert c.post("/api/auth/register", json={"email": "new@x.vn", "password": "du-dai-12345"}).status_code == 200


def test_production_refuses_unsafe_config():
    import pytest
    from app import config
    config.check_production(is_production=False, secret=config.DEV_SECRET_KEY)  # phát triển: không chặn
    good, origin = "k" * 40, ["https://launchpad.example.vn"]
    config.check_production(is_production=True, secret=good, origins=origin)
    for secret, origins in [(config.DEV_SECRET_KEY, origin), ("ngan", origin), (good, ["http://localhost:5173"]), (good, ["*"])]:
        with pytest.raises(RuntimeError):
            config.check_production(is_production=True, secret=secret, origins=origins)
    assert config.admin_password_problem(None) and config.admin_password_problem(config.DEV_ADMIN_PASSWORD) and config.admin_password_problem("ngan")
    assert config.admin_password_problem("mot-mat-khau-du-dai") is None
