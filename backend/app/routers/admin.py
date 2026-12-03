from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy import delete, func, select

from ..models.ledger import Budget, Category, Transaction, User
from ..schemas.admin import RegisteredUser, RegisteredUserPage
from ..schemas.transaction import MAX_ID
from ..services.auth import sessions
from .auth import DbSession, require_admin, require_same_origin

router = APIRouter(prefix="/api/admin", tags=["管理员"], dependencies=[Depends(require_admin)])
UserId = Annotated[int, Path(gt=0, le=MAX_ID)]


@router.get("/users", response_model=RegisteredUserPage)
def list_registered_users(
    db: DbSession,
    response: Response,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    is_deleted: bool = False,
) -> RegisteredUserPage:
    filters = (User.role == "user", User.is_deleted.is_(is_deleted))
    total = db.scalar(select(func.count()).select_from(User).where(*filters)) or 0
    offset = (page - 1) * page_size
    users = []
    if offset < total:
        rows = db.execute(
            select(User.id, User.username, User.created_at, User.is_deleted)
            .where(*filters)
            .order_by(User.created_at.desc(), User.id.desc())
            .offset(offset)
            .limit(page_size)
        )
        users = [
            RegisteredUser(id=str(user_id), username=username, created_at=created_at, is_deleted=deleted)
            for user_id, username, created_at, deleted in rows
        ]
    response.headers["Cache-Control"] = "no-store"
    return RegisteredUserPage(items=users, total=total, page=page, page_size=page_size)


def lock_registered_user(db: DbSession, user_id: int) -> User:
    user = db.scalar(select(User).where(User.id == user_id, User.role == "user").with_for_update())
    if user is None:
        raise HTTPException(status_code=404, detail="未找到该普通用户。")
    return user


def change_user_status(db: DbSession, user_id: int, is_deleted: bool) -> Response:
    user = lock_registered_user(db, user_id)
    user.is_deleted = is_deleted
    if is_deleted:
        sessions.revoke_user(user_id)
    db.commit()
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


@router.delete("/users/{user_id}", status_code=204, dependencies=[Depends(require_same_origin)])
def cancel_registered_user(user_id: UserId, db: DbSession) -> Response:
    return change_user_status(db, user_id, is_deleted=True)


@router.post("/users/{user_id}/restore", status_code=204, dependencies=[Depends(require_same_origin)])
def restore_registered_user(user_id: UserId, db: DbSession) -> Response:
    return change_user_status(db, user_id, is_deleted=False)


@router.delete("/users/{user_id}/permanent", status_code=204, dependencies=[Depends(require_same_origin)])
def permanently_delete_registered_user(user_id: UserId, db: DbSession) -> Response:
    user = lock_registered_user(db, user_id)
    if not user.is_deleted:
        raise HTTPException(status_code=409, detail="请先软删除该用户，再执行永久删除。")

    db.execute(delete(Transaction).where(Transaction.user_id == user_id))
    db.execute(delete(Budget).where(Budget.user_id == user_id))
    db.execute(delete(Category).where(Category.user_id == user_id))
    db.delete(user)
    db.commit()
    return Response(status_code=204, headers={"Cache-Control": "no-store"})
