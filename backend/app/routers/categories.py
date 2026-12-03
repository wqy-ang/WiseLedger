from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Response
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..config import ConfigurationError
from ..database import get_db
from ..models.ledger import Category, Transaction
from ..schemas.category import CategoryCreate, CategoryRename, CategoryResponse
from ..schemas.transaction import MAX_ID
from .auth import CurrentUserId, DbSession, OptionalAccount, lock_active_user
from .auth import reject_admin, require_same_origin


def category_session():
    try:
        yield from get_db()
    except ConfigurationError:
        raise HTTPException(status_code=503, detail="请先配置项目的数据库账号。") from None


router = APIRouter(prefix="/api", tags=["分类"])
CategoryId = Annotated[int, Path(gt=0, le=MAX_ID)]


@router.get("/categories", response_model=list[CategoryResponse], dependencies=[Depends(reject_admin)])
def list_categories(
    session: Annotated[Session, Depends(category_session)],
    account: OptionalAccount,
    response: Response,
) -> list[Category]:
    user_id = account.id if account is not None else None
    try:
        categories = session.scalars(
            select(Category).where(Category.visible_to(user_id)).order_by(Category.id)
        ).all()
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="数据库暂不可用，请检查 MySQL 和连接配置。") from None
    response.headers["Cache-Control"] = "no-store"
    return list(categories)


def require_owned_category(db: Session, user_id: int, category_id: int) -> Category:
    category = db.scalar(select(Category).where(
        Category.id == category_id, Category.user_id == user_id,
    ))
    if category is None:
        raise HTTPException(status_code=404, detail="未找到你的自定义分类。")
    return category


def require_available_name(
    db: Session, user_id: int, kind: str, name: str, category_id: int | None = None,
) -> None:
    statement = select(Category.id).where(
        Category.visible_to(user_id), Category.kind == kind, Category.name == name,
    )
    if category_id is not None:
        statement = statement.where(Category.id != category_id)
    if db.scalar(statement.limit(1)) is not None:
        raise HTTPException(status_code=409, detail="该类型已存在同名分类。")


@router.post(
    "/categories", status_code=201, response_model=CategoryResponse,
    dependencies=[Depends(require_same_origin)],
)
def create_category(payload: CategoryCreate, user_id: CurrentUserId, db: DbSession) -> Category:
    lock_active_user(db, user_id)
    require_available_name(db, user_id, payload.kind, payload.name)
    category = Category(user_id=user_id, name=payload.name, kind=payload.kind)
    db.add(category)
    db.commit()
    return category


@router.patch(
    "/categories/{category_id}", response_model=CategoryResponse,
    dependencies=[Depends(require_same_origin)],
)
def rename_category(
    category_id: CategoryId, payload: CategoryRename, user_id: CurrentUserId, db: DbSession,
) -> Category:
    lock_active_user(db, user_id)
    category = require_owned_category(db, user_id, category_id)
    require_available_name(db, user_id, category.kind, payload.name, category_id)
    category.name = payload.name
    db.commit()
    return category


@router.delete("/categories/{category_id}", status_code=204, dependencies=[Depends(require_same_origin)])
def delete_category(category_id: CategoryId, user_id: CurrentUserId, db: DbSession) -> Response:
    lock_active_user(db, user_id)
    category = require_owned_category(db, user_id, category_id)
    if db.scalar(select(Transaction.id).where(Transaction.category_id == category_id).limit(1)) is not None:
        raise HTTPException(status_code=409, detail="此分类已有账单关联，可以改名。")
    db.delete(category)
    db.commit()
    return Response(status_code=204)
