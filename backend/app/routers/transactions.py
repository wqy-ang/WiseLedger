from calendar import monthrange
from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models.ledger import Category, Transaction
from ..schemas.transaction import (
    MAX_ID,
    TransactionKind,
    TransactionPage,
    TransactionResponse,
    TransactionWrite,
)
from .auth import CurrentUserId, DbSession, require_same_origin

router = APIRouter(prefix="/api/transactions", tags=["收支明细"])
RecordId = Annotated[int, Path(gt=0, le=MAX_ID)]
CategoryFilter = Annotated[int | None, Query(gt=0, le=MAX_ID)]
MonthFilter = Annotated[str | None, Query(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")]


def to_response(record: Transaction, category_name: str) -> TransactionResponse:
    return TransactionResponse(
        id=str(record.id),
        kind=record.kind,
        category_id=record.category_id,
        category_name=category_name,
        amount=record.amount,
        occurred_on=record.occurred_on,
        note=record.note,
    )


def owner_filter(record_id: int, user_id: int):
    return (Transaction.id == record_id, Transaction.user_id == user_id)


def require_owned_record(db: Session, record_id: int, user_id: int) -> Transaction:
    record = db.scalar(select(Transaction).where(*owner_filter(record_id, user_id)).with_for_update())
    if record is None:
        raise HTTPException(status_code=404, detail="这条收支记录不存在。")
    return record


def require_category(db: Session, payload: TransactionWrite) -> Category:
    category = db.get(Category, payload.category_id)
    if category is None or category.kind != payload.kind:
        raise HTTPException(status_code=422, detail="请选择相同收支类型的有效分类。")
    return category


def apply_data(record: Transaction, payload: TransactionWrite) -> None:
    record.kind = payload.kind
    record.category_id = payload.category_id
    record.amount = Decimal(payload.amount).quantize(Decimal("0.01"))
    record.occurred_on = payload.occurred_on
    record.note = payload.note or None


@router.get("", response_model=TransactionPage)
def list_transactions(
    user_id: CurrentUserId,
    db: DbSession,
    month: MonthFilter = None,
    kind: TransactionKind | None = None,
    category_id: CategoryFilter = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> TransactionPage:
    filters = [Transaction.user_id == user_id]
    if month is not None:
        year, month_number = map(int, month.split("-"))
        if year < 1000:
            raise HTTPException(status_code=422, detail="请选择 1000 年至 9999 年之间的月份。")
        last_day = monthrange(year, month_number)[1]
        filters.append(Transaction.occurred_on.between(
            date(year, month_number, 1), date(year, month_number, last_day)
        ))
    if kind is not None:
        filters.append(Transaction.kind == kind)
    if category_id is not None:
        filters.append(Transaction.category_id == category_id)

    total = db.scalar(select(func.count()).select_from(Transaction).where(*filters)) or 0
    offset = (page - 1) * page_size
    items = []
    if offset < total:
        rows = db.execute(
            select(Transaction, Category.name)
            .join(Category, Category.id == Transaction.category_id)
            .where(*filters)
            .order_by(Transaction.occurred_on.desc(), Transaction.id.desc())
            .offset(offset)
            .limit(page_size)
        )
        items = [to_response(record, category_name) for record, category_name in rows]
    return TransactionPage(items=items, total=total, page=page, page_size=page_size)


@router.get("/{record_id}", response_model=TransactionResponse)
def get_transaction(record_id: RecordId, user_id: CurrentUserId, db: DbSession) -> TransactionResponse:
    row = db.execute(
        select(Transaction, Category.name)
        .join(Category, Category.id == Transaction.category_id)
        .where(*owner_filter(record_id, user_id))
    ).one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="这条收支记录不存在。")
    return to_response(*row)


@router.post("", status_code=201, response_model=TransactionResponse,
             dependencies=[Depends(require_same_origin)])
def create_transaction(
    payload: TransactionWrite, user_id: CurrentUserId, db: DbSession,
) -> TransactionResponse:
    category = require_category(db, payload)
    record = Transaction(user_id=user_id)
    apply_data(record, payload)
    db.add(record)
    db.commit()
    return to_response(record, category.name)


@router.put("/{record_id}", response_model=TransactionResponse,
            dependencies=[Depends(require_same_origin)])
def update_transaction(
    record_id: RecordId, payload: TransactionWrite, user_id: CurrentUserId, db: DbSession,
) -> TransactionResponse:
    record = require_owned_record(db, record_id, user_id)
    category = require_category(db, payload)
    apply_data(record, payload)
    db.commit()
    return to_response(record, category.name)


@router.delete("/{record_id}", status_code=204, dependencies=[Depends(require_same_origin)])
def delete_transaction(record_id: RecordId, user_id: CurrentUserId, db: DbSession) -> Response:
    record = require_owned_record(db, record_id, user_id)
    db.delete(record)
    db.commit()
    return Response(status_code=204)
