from calendar import monthrange
from datetime import date
from decimal import Decimal, ROUND_DOWN

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models.ledger import Budget, Category, Transaction
from ..schemas.monthly import BudgetStatus, BudgetSummary, CategoryTotal, MonthlySummary
from ..schemas.transaction import TransactionResponse

ZERO = Decimal("0.00")
CENTS = Decimal("0.01")
WARNING_PERCENT = Decimal("80.00")


def month_bounds(month: str) -> tuple[date, date]:
    year, number = map(int, month.split("-"))
    return date(year, number, 1), date(year, number, monthrange(year, number)[1])


def month_scope(user_id: int, first_day: date, last_day: date):
    return Transaction.user_id == user_id, Transaction.occurred_on.between(first_day, last_day)


def budget_amount(db: Session, user_id: int, first_day: date) -> Decimal | None:
    return db.scalar(select(Budget.amount).where(
        Budget.user_id == user_id, Budget.budget_month == first_day
    ))


def monthly_spending(db: Session, user_id: int, first_day: date, last_day: date) -> Decimal:
    return db.scalar(select(func.sum(Transaction.amount)).where(
        *month_scope(user_id, first_day, last_day), Transaction.kind == "expense"
    )) or ZERO


def summarize_budget(month: str, amount: Decimal | None, spent: Decimal) -> BudgetSummary:
    used_percent = None
    remaining = None
    status: BudgetStatus = "unset"
    if amount is not None:
        remaining = amount - spent
        used_percent = (spent * 100 / amount).quantize(CENTS, rounding=ROUND_DOWN)
        if spent > amount:
            status = "exceeded"
        elif spent == amount:
            status = "reached"
        elif spent * 100 >= amount * WARNING_PERCENT:
            status = "warning"
        else:
            status = "normal"

    return BudgetSummary(
        month=month, amount=amount, spent=spent, remaining=remaining,
        used_percent=used_percent, status=status,
    )


def get_monthly_summary(db: Session, user_id: int, month: str) -> MonthlySummary:
    first_day, last_day = month_bounds(month)
    scope = month_scope(user_id, first_day, last_day)
    amount_sum = func.sum(Transaction.amount)
    group_rows = db.execute(
        select(Category.id, Category.name, Category.kind, amount_sum, func.count(Transaction.id))
        .join(Transaction, (Transaction.category_id == Category.id) & (Transaction.kind == Category.kind))
        .where(*scope)
        .group_by(Category.id, Category.name, Category.kind)
        .order_by(amount_sum.desc(), Category.id)
    )
    categories = [
        CategoryTotal(category_id=str(category_id), name=name, kind=kind, amount=amount, count=count)
        for category_id, name, kind, amount, count in group_rows
    ]
    income = sum((entry.amount for entry in categories if entry.kind == "income"), ZERO)
    expense = sum((entry.amount for entry in categories if entry.kind == "expense"), ZERO)
    recent_rows = db.execute(
        select(Transaction, Category.name)
        .join(Category, Category.id == Transaction.category_id)
        .where(*scope)
        .order_by(Transaction.occurred_on.desc(), Transaction.id.desc())
        .limit(5)
    )
    recent = [
        TransactionResponse(
            id=str(record.id), kind=record.kind, category_id=record.category_id,
            category_name=name, amount=record.amount, occurred_on=record.occurred_on,
            note=record.note,
        )
        for record, name in recent_rows
    ]
    return MonthlySummary(
        month=month, income=income, expense=expense, balance=income - expense,
        record_count=sum(entry.count for entry in categories),
        categories=categories, recent=recent,
        budget=summarize_budget(month, budget_amount(db, user_id, first_day), expense),
    )
