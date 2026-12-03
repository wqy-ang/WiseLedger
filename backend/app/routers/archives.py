from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.ledger import LedgerArchive
from ..schemas.monthly import MonthKey
from .auth import CurrentUserId, DbSession, lock_active_user, require_same_origin

router = APIRouter(prefix="/api/archives", tags=["月度账本归档"])


def require_open_months(db: Session, user_id: int, *dates: date) -> None:
    months = {value.replace(day=1) for value in dates}
    archived = db.scalar(
        select(LedgerArchive.ledger_month)
        .where(LedgerArchive.user_id == user_id, LedgerArchive.ledger_month.in_(months))
        .order_by(LedgerArchive.ledger_month)
        .limit(1)
    )
    if archived is not None:
        raise HTTPException(
            status_code=409,
            detail=f"{archived:%Y-%m} 账本已归档，请先恢复该月份，再修改其中的账单。",
        )


@router.get("", response_model=list[MonthKey])
def list_archives(user_id: CurrentUserId, db: DbSession, response: Response) -> list[str]:
    months = db.scalars(
        select(LedgerArchive.ledger_month)
        .where(LedgerArchive.user_id == user_id)
        .order_by(LedgerArchive.ledger_month.desc())
    )
    response.headers["Cache-Control"] = "no-store"
    return [f"{month:%Y-%m}" for month in months]


@router.put("/{month}", status_code=204, dependencies=[Depends(require_same_origin)])
def archive_month(month: MonthKey, user_id: CurrentUserId, db: DbSession) -> Response:
    lock_active_user(db, user_id)
    month_start = date.fromisoformat(f"{month}-01")
    if db.get(LedgerArchive, (user_id, month_start)) is None:
        db.add(LedgerArchive(user_id=user_id, ledger_month=month_start))
        db.commit()
    return Response(status_code=204)


@router.delete("/{month}", status_code=204, dependencies=[Depends(require_same_origin)])
def restore_month(month: MonthKey, user_id: CurrentUserId, db: DbSession) -> Response:
    lock_active_user(db, user_id)
    month_start = date.fromisoformat(f"{month}-01")
    archive = db.get(LedgerArchive, (user_id, month_start))
    if archive is not None:
        db.delete(archive)
        db.commit()
    return Response(status_code=204)
