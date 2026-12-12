from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import bcrypt
import jwt

ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("ascii"))
    except ValueError:
        return False


def birth_password(birth: date) -> str:
    """首次登入密碼：生日 YYYYMMDD。"""
    return birth.strftime("%Y%m%d")


def birth_variants(birth: date) -> set[str]:
    """與生日相同的各種寫法，新密碼不可使用。"""
    return {
        birth.strftime("%Y%m%d"),
        birth.strftime("%Y-%m-%d"),
        birth.strftime("%Y/%m/%d"),
        birth.strftime("%m%d%Y"),
        birth.strftime("%d%m%Y"),
    }


def create_access_token(employee_id: int, secret: str, expire_minutes: int) -> tuple[str, datetime]:
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=expire_minutes)
    payload = {"sub": str(employee_id), "role": "employee", "exp": expires_at}
    return jwt.encode(payload, secret, algorithm=ALGORITHM), expires_at


def decode_access_token(token: str, secret: str) -> int:
    """回傳 employee_id；token 無效時拋出 jwt.InvalidTokenError。"""
    payload = jwt.decode(token, secret, algorithms=[ALGORITHM], options={"require": ["exp", "sub"]})
    if payload.get("role") != "employee":
        raise jwt.InvalidTokenError("not an employee token")
    return int(payload["sub"])
