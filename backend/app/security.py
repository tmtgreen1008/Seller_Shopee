from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .config import SECRET_KEY, TOKEN_MINUTES
from .db import get_db
from .models import User

ALGORITHM = "HS256"
oauth2 = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def hash_password(p: str) -> str:
    return bcrypt.hashpw(p.encode()[:72], bcrypt.gensalt()).decode()


def verify_password(p: str, h: str) -> bool:
    return bcrypt.checkpw(p.encode()[:72], h.encode())


def _pw_version(user: User) -> str:
    """Dấu vết của mật khẩu hiện tại: đổi mật khẩu thì mọi token cũ hết hiệu lực."""
    return user.password_hash[-10:]


def create_token(user: User, minutes: int = TOKEN_MINUTES) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    return jwt.encode({"sub": str(user.id), "role": user.role, "pv": _pw_version(user), "exp": exp}, SECRET_KEY, ALGORITHM)


def current_user(token: str = Depends(oauth2), db: Session = Depends(get_db)) -> User:
    try:
        data = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user = db.get(User, int(data["sub"]))
    except Exception:
        raise HTTPException(401, "Token không hợp lệ")
    if not user:
        raise HTTPException(401, "Không tìm thấy người dùng")
    if data.get("pv") != _pw_version(user):
        raise HTTPException(401, "Phiên đăng nhập đã hết hiệu lực. Hãy đăng nhập lại.")
    if not user.is_active:
        raise HTTPException(401, "Tài khoản đã bị khóa")
    return user


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Chỉ Admin được phép")
    return user
