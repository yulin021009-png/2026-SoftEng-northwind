from __future__ import annotations

import math
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from ..config import Settings
from ..db.router import DB, DBRouter, to_date, to_datetime, utcnow
from ..deps import get_current_employee, get_db, get_router, get_settings_dep
from ..security import (
    birth_password,
    birth_variants,
    create_access_token,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["認證"])


class LoginIn(BaseModel):
    employee_id: int = Field(gt=0, description="員工編號")
    password: str = Field(min_length=1, max_length=128, description="密碼（首次登入為生日 YYYYMMDD）")


class PasswordIn(BaseModel):
    old_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=64)


def _employee_out(emp: dict) -> dict:
    return {
        "employee_id": emp["employee_id"],
        "first_name": emp["first_name"],
        "last_name": emp["last_name"],
        "title": emp["title"],
    }


def _create_initial_account(db: DB, emp: dict) -> dict | None:
    """第一次登入時建立帳號，初始密碼為生日。"""
    birth = to_date(emp["birth_date"])
    if birth is None:
        return None
    acc = {
        "employee_id": emp["employee_id"],
        "password_hash": hash_password(birth_password(birth)),
        "must_change_password": True,
        "failed_attempts": 0,
        "locked_until": None,
    }
    db.execute(
        """
        INSERT INTO employee_accounts (employee_id, password_hash, must_change_password, failed_attempts)
        VALUES (:employee_id, :password_hash, :must_change_password, :failed_attempts)
        """,
        **{k: acc[k] for k in ("employee_id", "password_hash", "must_change_password", "failed_attempts")},
    )
    return acc


@router.post("/login", summary="員工登入（employee_id + 密碼），回傳 JWT")
def login(
    body: LoginIn,
    dbr: DBRouter = Depends(get_router),
    settings: Settings = Depends(get_settings_dep),
):
    now = utcnow()
    error: tuple[int, str] | None = None
    result: dict | None = None

    # 失敗次數必須寫入資料庫，因此錯誤在交易提交後才拋出
    with dbr.begin() as db:
        emp = db.one(
            "SELECT employee_id, first_name, last_name, title, birth_date FROM employees WHERE employee_id = :id",
            id=body.employee_id,
        )
        acc = None
        if emp is not None:
            acc = db.one("SELECT * FROM employee_accounts WHERE employee_id = :id", id=body.employee_id)
            if acc is None:
                acc = _create_initial_account(db, emp)

        if emp is None or acc is None:
            error = (status.HTTP_401_UNAUTHORIZED, "員工編號或密碼錯誤")
        else:
            locked_until = to_datetime(acc["locked_until"])
            if locked_until and locked_until > now:
                minutes = math.ceil((locked_until - now).total_seconds() / 60)
                error = (status.HTTP_423_LOCKED, f"帳號已鎖定，請於 {minutes} 分鐘後再試")
            elif not verify_password(body.password, acc["password_hash"]):
                failed = int(acc["failed_attempts"] or 0) + 1
                if failed >= settings.max_failed_attempts:
                    db.execute(
                        "UPDATE employee_accounts SET failed_attempts = 0, locked_until = :until WHERE employee_id = :id",
                        until=db.ts(now + timedelta(minutes=settings.lock_minutes)),
                        id=body.employee_id,
                    )
                    error = (
                        status.HTTP_423_LOCKED,
                        f"密碼錯誤已達 {settings.max_failed_attempts} 次，帳號鎖定 {settings.lock_minutes} 分鐘",
                    )
                else:
                    db.execute(
                        "UPDATE employee_accounts SET failed_attempts = :n WHERE employee_id = :id",
                        n=failed,
                        id=body.employee_id,
                    )
                    error = (
                        status.HTTP_401_UNAUTHORIZED,
                        f"員工編號或密碼錯誤（再錯 {settings.max_failed_attempts - failed} 次將鎖定帳號）",
                    )
            else:
                db.execute(
                    """
                    UPDATE employee_accounts
                    SET failed_attempts = 0, locked_until = NULL, last_login_at = :now
                    WHERE employee_id = :id
                    """,
                    now=db.ts(now),
                    id=body.employee_id,
                )
                token, expires_at = create_access_token(
                    body.employee_id, settings.jwt_secret, settings.jwt_expire_minutes
                )
                result = {
                    "access_token": token,
                    "token_type": "bearer",
                    "expires_at": expires_at.isoformat(),
                    "must_change_password": bool(acc["must_change_password"]),
                    "employee": _employee_out(emp),
                }

    if error:
        raise HTTPException(*error)
    return result


@router.put("/password", summary="變更密碼（首次登入強制，不可與生日相同）")
def change_password(
    body: PasswordIn,
    emp: dict = Depends(get_current_employee),
    db: DB = Depends(get_db),
):
    if db.failover:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "目前使用備援資料庫，暫時無法變更密碼")

    acc = db.one("SELECT password_hash FROM employee_accounts WHERE employee_id = :id", id=emp["employee_id"])
    if acc is None or not verify_password(body.old_password, acc["password_hash"]):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "目前密碼錯誤")
    if body.new_password == body.old_password:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "新密碼不可與目前密碼相同")
    birth = to_date(emp["birth_date"])
    if birth and body.new_password in birth_variants(birth):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "新密碼不可與生日相同")

    db.execute(
        "UPDATE employee_accounts SET password_hash = :h, must_change_password = :f WHERE employee_id = :id",
        h=hash_password(body.new_password),
        f=False,
        id=emp["employee_id"],
    )
    return {"message": "密碼已更新", "must_change_password": False}
