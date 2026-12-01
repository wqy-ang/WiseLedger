from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy import delete, func, select

from ..models.ledger import Budget, Transaction, User
from ..schemas.admin import RegisteredUser, RegisteredUserPage
from ..schemas.transaction import MAX_ID
from ..services.auth import sessions
from .auth import DbSession, require_admin, require_same_origin

router = APIRouter(prefix="/api/admin", tags=["管理员"], dependencies=[Depends(require_admin)])


@router.get("/users", response_model=RegisteredUserPage)
def list_registered_users(
    db: DbSession,
    response: Response,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> RegisteredUserPage:
    ordinary_user = User.role == "user"
    total = db.scalar(select(func.count()).select_from(User).where(ordinary_user)) or 0
    offset = (page - 1) * page_size
    users = []
    if offset < total:
        rows = db.execute(
            select(User.id, User.username, User.created_at)
            .where(ordinary_user)
            .order_by(User.created_at.desc(), User.id.desc())
            .offset(offset)
            .limit(page_size)
        )
        users = [
            RegisteredUser(id=str(user_id), username=username, created_at=created_at)
            for user_id, username, created_at in rows
        ]
    response.headers["Cache-Control"] = "no-store"
    return RegisteredUserPage(items=users, total=total, page=page, page_size=page_size)


@router.delete("/users/{user_id}", status_code=204, dependencies=[Depends(require_same_origin)])
def cancel_registered_user(user_id: Annotated[int, Path(gt=0, le=MAX_ID)], db: DbSession) -> Response:
    user = db.scalar(select(User).where(User.id == user_id, User.role == "user").with_for_update())
    if user is None:
        raise HTTPException(status_code=404, detail="未找到该普通用户。")

    db.execute(delete(Transaction).where(Transaction.user_id == user_id))
    db.execute(delete(Budget).where(Budget.user_id == user_id))
    db.delete(user)
    db.commit()
    sessions.revoke_user(user_id)
    return Response(status_code=204, headers={"Cache-Control": "no-store"})
