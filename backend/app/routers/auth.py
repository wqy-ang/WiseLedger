"""Shared sign-in and role-aware authentication dependencies."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import APIKeyCookie
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db, get_session_factory
from ..models.ledger import User
from ..schemas.auth import AccountResponse, ChangePasswordRequest, LoginRequest, RegisterRequest
from ..services.auth import (
    ADMIN_USERNAME,
    SESSION_COOKIE_NAME,
    SESSION_COOKIE_PATH,
    SESSION_TTL_SECONDS,
    hash_password,
    sessions,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["账号"])
session_cookie = APIKeyCookie(name=SESSION_COOKIE_NAME, auto_error=False)
DbSession = Annotated[Session, Depends(get_db)]
SessionToken = Annotated[str | None, Depends(session_cookie)]


def require_same_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin is not None and origin != str(request.base_url).rstrip("/"):
        raise HTTPException(status_code=403, detail="请通过智账网站访问该接口。")


def account_response(user: User) -> AccountResponse:
    return AccountResponse(id=user.id, username=user.username, role=user.role, theme=user.theme)


def get_optional_account(token: SessionToken) -> AccountResponse | None:
    user_id = sessions.user_id(token) if token else None
    if user_id is None:
        return None
    with get_session_factory()() as db:
        user = db.get(User, user_id)
        if user is None or user.is_deleted:
            sessions.revoke(token)
            return None
        return account_response(user)


OptionalAccount = Annotated[AccountResponse | None, Depends(get_optional_account)]


def require_account(account: OptionalAccount) -> AccountResponse:
    if account is None:
        raise HTTPException(status_code=401, detail="请先登录。")
    return account


SignedInAccount = Annotated[AccountResponse, Depends(require_account)]


def reject_admin(account: OptionalAccount) -> None:
    if account is not None and account.role == "admin":
        raise HTTPException(status_code=403, detail="管理员请使用管理后台。")


def get_current_user_id(account: SignedInAccount) -> int:
    if account.role != "user":
        raise HTTPException(status_code=403, detail="管理员请使用管理后台。")
    return account.id


def require_admin(account: SignedInAccount) -> None:
    if account.role != "admin":
        raise HTTPException(status_code=403, detail="只有管理员可以执行此操作。")


CurrentUserId = Annotated[int, Depends(get_current_user_id)]


def lock_active_user(db: Session, user_id: int) -> None:
    active_user_id = db.scalar(select(User.id).where(
        User.id == user_id, User.is_deleted.is_(False),
    ).with_for_update())
    if active_user_id is None:
        raise HTTPException(status_code=401, detail="请先登录。")


def clear_cookie(response: Response, request: Request, path: str) -> None:
    response.delete_cookie(
        SESSION_COOKIE_NAME,
        path=path,
        secure=request.url.scheme == "https",
        httponly=True,
        samesite="strict",
    )


@router.post(
    "/register", status_code=201, response_model=AccountResponse,
    dependencies=[Depends(require_same_origin)],
)
def register(payload: RegisterRequest, db: DbSession, response: Response) -> AccountResponse:
    if payload.username.casefold() == ADMIN_USERNAME.casefold():
        raise HTTPException(status_code=409, detail="该用户名已被使用。")

    user = User(
        username=payload.username,
        password_hash=hash_password(payload.password.get_secret_value()),
        role="user",
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if exc.orig.args and exc.orig.args[0] == 1062:
            raise HTTPException(status_code=409, detail="该用户名已被使用。") from None
        raise
    response.headers["Cache-Control"] = "no-store"
    return account_response(user)


@router.post("/login", response_model=AccountResponse, dependencies=[Depends(require_same_origin)])
def login(payload: LoginRequest, request: Request, db: DbSession, response: Response) -> AccountResponse:
    user = db.scalar(
        select(User).where(User.username == payload.username, User.is_deleted.is_(False)).with_for_update()
    )
    stored_hash = user.password_hash if user is not None else None
    valid = verify_password(payload.password.get_secret_value(), stored_hash)
    if user is None or not valid:
        raise HTTPException(status_code=401, detail="用户名或密码不正确。")

    sessions.revoke(request.cookies.get(SESSION_COOKIE_NAME))
    token = sessions.create(user.id)
    clear_cookie(response, request, "/api")
    response.set_cookie(
        SESSION_COOKIE_NAME,
        token,
        max_age=SESSION_TTL_SECONDS,
        path=SESSION_COOKIE_PATH,
        secure=request.url.scheme == "https",
        httponly=True,
        samesite="strict",
    )
    response.headers["Cache-Control"] = "no-store"
    return account_response(user)


@router.get("/me", response_model=AccountResponse)
def current_account(account: SignedInAccount, response: Response) -> AccountResponse:
    response.headers["Cache-Control"] = "no-store"
    return account


@router.put("/password", status_code=204, dependencies=[Depends(require_same_origin)])
def change_password(
    payload: ChangePasswordRequest, user_id: CurrentUserId, token: SessionToken,
    request: Request, db: DbSession,
) -> Response:
    user = db.scalar(
        select(User).where(User.id == user_id, User.is_deleted.is_(False)).with_for_update()
    )
    if user is None or token is None or sessions.user_id(token) != user_id:
        raise HTTPException(status_code=401, detail="请先登录。")

    current = payload.current_password.get_secret_value()
    new = payload.new_password.get_secret_value()
    if not verify_password(current, user.password_hash):
        raise HTTPException(status_code=400, detail="旧密码不正确。")
    if current == new:
        raise HTTPException(status_code=422, detail="新密码须与旧密码不同。")

    user.password_hash = hash_password(new)
    db.commit()
    sessions.revoke_user(user_id)
    response = Response(status_code=204, headers={"Cache-Control": "no-store"})
    clear_cookie(response, request, SESSION_COOKIE_PATH)
    clear_cookie(response, request, "/api")
    return response


@router.post("/logout", status_code=204, dependencies=[Depends(require_same_origin)])
def logout(token: SessionToken, request: Request) -> Response:
    sessions.revoke(token)
    response = Response(status_code=204, headers={"Cache-Control": "no-store"})
    clear_cookie(response, request, SESSION_COOKIE_PATH)
    clear_cookie(response, request, "/api")
    return response
