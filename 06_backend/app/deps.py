from __future__ import annotations

from typing import Iterator

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import Settings
from .db.router import DB, DBRouter
from .security import decode_access_token

bearer = HTTPBearer(auto_error=False)


def get_settings_dep(request: Request) -> Settings:
    return request.app.state.settings


def get_router(request: Request) -> DBRouter:
    return request.app.state.db


def get_db(router: DBRouter = Depends(get_router)) -> Iterator[DB]:
    with router.begin() as db:
        yield db


def get_current_employee(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    settings: Settings = Depends(get_settings_dep),
    db: DB = Depends(get_db),
) -> dict:
    unauthorized = HTTPException(
        status.HTTP_401_UNAUTHORIZED, "登入已失效，請重新登入", headers={"WWW-Authenticate": "Bearer"}
    )
    if creds is None:
        raise unauthorized
    try:
        employee_id = decode_access_token(creds.credentials, settings.jwt_secret)
    except jwt.InvalidTokenError:
        raise unauthorized from None

    emp = db.one(
        """
        SELECT e.employee_id, e.first_name, e.last_name, e.title, e.birth_date,
               a.must_change_password
        FROM employees e
        JOIN employee_accounts a ON a.employee_id = e.employee_id
        WHERE e.employee_id = :id
        """,
        id=employee_id,
    )
    if emp is None:
        raise unauthorized
    emp["must_change_password"] = bool(emp["must_change_password"])
    return emp


def require_active_employee(emp: dict = Depends(get_current_employee)) -> dict:
    """已登入且已完成首次變更密碼。"""
    if emp["must_change_password"]:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "首次登入請先變更密碼")
    return emp
