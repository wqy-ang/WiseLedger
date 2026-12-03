from calendar import monthrange
from datetime import date
from decimal import Decimal
from io import BytesIO
from json import dumps
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models.ledger import Category, Transaction
from ..schemas.transaction import (
    MAX_ID,
    TagText,
    TransactionKind,
    TransactionPage,
    TransactionResponse,
    TransactionWrite,
)
from ..services.transaction_excel import (
    MAX_ROWS,
    MAX_UPLOAD_BYTES,
    XLSX_MEDIA_TYPE,
    ExcelFormatError,
    build_workbook,
    read_workbook,
)
from .archives import require_open_months
from .auth import CurrentUserId, DbSession, lock_active_user, require_same_origin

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
        tags=record.tags,
    )


def owner_filter(record_id: int, user_id: int):
    return (
        Transaction.id == record_id,
        Transaction.user_id == user_id,
        Transaction.is_deleted.is_(False),
    )


def require_owned_record(db: Session, record_id: int, user_id: int) -> Transaction:
    record = db.scalar(select(Transaction).where(*owner_filter(record_id, user_id)).with_for_update())
    if record is None:
        raise HTTPException(status_code=404, detail="这条收支记录不存在。")
    return record


def require_category(db: Session, user_id: int, payload: TransactionWrite) -> Category:
    category = db.scalar(select(Category).where(
        Category.id == payload.category_id, Category.kind == payload.kind, Category.visible_to(user_id),
    ))
    if category is None:
        raise HTTPException(status_code=422, detail="请选择相同收支类型的有效分类。")
    return category


def apply_data(record: Transaction, payload: TransactionWrite) -> None:
    record.kind = payload.kind
    record.category_id = payload.category_id
    record.amount = Decimal(payload.amount).quantize(Decimal("0.01"))
    record.occurred_on = payload.occurred_on
    record.note = payload.note or None
    if "tags" in payload.model_fields_set:
        record.tags = payload.tags


def transaction_filters(
    user_id: int, month: str | None, kind: TransactionKind | None, category_id: int | None,
    tag: str | None,
):
    filters = [Transaction.user_id == user_id, Transaction.is_deleted.is_(False)]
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
    if tag is not None:
        filters.append(func.json_contains(Transaction.tags, dumps(tag, ensure_ascii=False)) == 1)
    return filters


def ordered_transactions(filters):
    return (
        select(Transaction, Category.name)
        .join(Category, Category.id == Transaction.category_id)
        .where(*filters)
        .order_by(Transaction.occurred_on.desc(), Transaction.id.desc())
    )


@router.get("", response_model=TransactionPage)
def list_transactions(
    user_id: CurrentUserId,
    db: DbSession,
    month: MonthFilter = None,
    kind: TransactionKind | None = None,
    category_id: CategoryFilter = None,
    tag: TagText | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> TransactionPage:
    filters = transaction_filters(user_id, month, kind, category_id, tag)
    total = db.scalar(select(func.count()).select_from(Transaction).where(*filters)) or 0
    offset = (page - 1) * page_size
    items = []
    if offset < total:
        rows = db.execute(ordered_transactions(filters).offset(offset).limit(page_size))
        items = [to_response(record, category_name) for record, category_name in rows]
    return TransactionPage(items=items, total=total, page=page, page_size=page_size)


def xlsx_download(workbook: BytesIO, filename: str) -> Response:
    return Response(
        content=workbook.getvalue(),
        media_type=XLSX_MEDIA_TYPE,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/excel/template", response_class=Response)
def download_excel_template(user_id: CurrentUserId, db: DbSession) -> Response:
    categories = db.scalars(
        select(Category).where(Category.visible_to(user_id)).order_by(Category.kind, Category.id)
    ).all()
    return xlsx_download(build_workbook((), categories), "WiseLedger-template.xlsx")


@router.get("/excel/export", response_class=Response)
def export_excel(
    user_id: CurrentUserId,
    db: DbSession,
    month: MonthFilter = None,
    kind: TransactionKind | None = None,
    category_id: CategoryFilter = None,
    tag: TagText | None = None,
) -> Response:
    filters = transaction_filters(user_id, month, kind, category_id, tag)
    rows = db.execute(ordered_transactions(filters).limit(MAX_ROWS + 1)).all()
    if len(rows) > MAX_ROWS:
        raise HTTPException(status_code=422, detail=f"最多导出 {MAX_ROWS} 条账单，请缩小筛选范围。")
    return xlsx_download(build_workbook(rows), f"WiseLedger-{month or 'all'}.xlsx")


async def read_excel_upload(request: Request) -> BytesIO:
    content_type = request.headers.get("content-type", "").split(";", 1)[0].strip()
    if content_type not in (XLSX_MEDIA_TYPE, "application/octet-stream"):
        raise HTTPException(status_code=415, detail="请选择 .xlsx 工作簿。")
    source = BytesIO()
    async for chunk in request.stream():
        if source.tell() + len(chunk) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="文件超过 5 MB，请拆分后上传。")
        source.write(chunk)
    source.seek(0)
    return source


@router.post(
    "/excel/import",
    status_code=201,
    dependencies=[Depends(require_same_origin)],
    openapi_extra={"requestBody": {"required": True, "content": {
        XLSX_MEDIA_TYPE: {"schema": {"type": "string", "format": "binary"}},
    }}},
)
def import_excel(
    user_id: CurrentUserId,
    source: Annotated[BytesIO, Depends(read_excel_upload)],
    db: DbSession,
) -> dict[str, int]:
    lock_active_user(db, user_id)
    try:
        payloads = read_workbook(source, db.scalars(select(Category).where(Category.visible_to(user_id))))
    except ExcelFormatError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None

    require_open_months(db, user_id, *(payload.occurred_on for payload in payloads))
    for payload in payloads:
        record = Transaction(user_id=user_id)
        apply_data(record, payload)
        db.add(record)
    db.commit()
    return {"imported": len(payloads)}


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
    lock_active_user(db, user_id)
    require_open_months(db, user_id, payload.occurred_on)
    category = require_category(db, user_id, payload)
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
    lock_active_user(db, user_id)
    record = require_owned_record(db, record_id, user_id)
    require_open_months(db, user_id, record.occurred_on, payload.occurred_on)
    category = require_category(db, user_id, payload)
    apply_data(record, payload)
    db.commit()
    return to_response(record, category.name)


@router.delete("/{record_id}", status_code=204, dependencies=[Depends(require_same_origin)])
def delete_transaction(record_id: RecordId, user_id: CurrentUserId, db: DbSession) -> Response:
    lock_active_user(db, user_id)
    record = require_owned_record(db, record_id, user_id)
    require_open_months(db, user_id, record.occurred_on)
    record.is_deleted = True
    db.commit()
    return Response(status_code=204)
