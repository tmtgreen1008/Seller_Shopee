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
