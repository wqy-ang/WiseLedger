from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..config import ConfigurationError
from ..database import get_db
from ..models.ledger import Category
from ..schemas.category import CategoryResponse
from .auth import reject_admin


def category_session():
    try:
        yield from get_db()
    except ConfigurationError:
        raise HTTPException(status_code=503, detail="请先配置项目的数据库账号。") from None


router = APIRouter(prefix="/api", tags=["分类"])


@router.get("/categories", response_model=list[CategoryResponse], dependencies=[Depends(reject_admin)])
def list_categories(session: Annotated[Session, Depends(category_session)]) -> list[Category]:
    """Return the shared income and expense categories."""
    try:
        return list(session.scalars(select(Category).order_by(Category.id)))
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="数据库暂不可用，请检查 MySQL 和连接配置。") from None
