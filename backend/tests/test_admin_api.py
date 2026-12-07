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
