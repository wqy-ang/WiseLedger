from decimal import Decimal

from fastapi import APIRouter, Depends, Response
from sqlalchemy.dialects.mysql import insert

from ..models.ledger import Budget
from ..schemas.monthly import BudgetSummary, BudgetWrite, MonthKey, MonthlySummary, PeriodReport, YearKey
from ..services.monthly import (
    CENTS,
    WARNING_PERCENT,
    budget_amount,
    get_monthly_summary,
    get_period_report,
    month_bounds,
    monthly_spending,
    summarize_budget,
)
from .auth import CurrentUserId, DbSession, require_same_origin

router = APIRouter(prefix="/api", tags=["预算与统计"])


@router.get("/budgets/{month}", response_model=BudgetSummary)
def get_budget(month: MonthKey, user_id: CurrentUserId, db: DbSession) -> BudgetSummary:
    first_day, last_day = month_bounds(month)
    amount = budget_amount(db, user_id, first_day)
    spent = monthly_spending(db, user_id, first_day, last_day)
    return summarize_budget(month, amount, spent)


@router.put(
    "/budgets/{month}", response_model=BudgetSummary,
    dependencies=[Depends(require_same_origin)],
)
def set_budget(month: MonthKey, payload: BudgetWrite, user_id: CurrentUserId, db: DbSession) -> BudgetSummary:
    first_day, last_day = month_bounds(month)
    amount = Decimal(payload.amount).quantize(CENTS)
    statement = insert(Budget).values(
        user_id=user_id, budget_month=first_day, amount=amount, alert_percent=WARNING_PERCENT,
    )
    db.execute(statement.on_duplicate_key_update(amount=amount, alert_percent=WARNING_PERCENT))
    spent = monthly_spending(db, user_id, first_day, last_day)
    db.commit()
    return summarize_budget(month, amount, spent)


@router.get("/statistics/{month}", response_model=MonthlySummary)
def get_statistics(month: MonthKey, user_id: CurrentUserId, db: DbSession) -> MonthlySummary:
    return get_monthly_summary(db, user_id, month)


@router.get("/reports/monthly/{month}", response_model=PeriodReport)
def monthly_report(month: MonthKey, user_id: CurrentUserId, db: DbSession, response: Response) -> PeriodReport:
    response.headers["Cache-Control"] = "no-store"
    return get_period_report(db, user_id, month)


@router.get("/reports/annual/{year}", response_model=PeriodReport)
def annual_report(year: YearKey, user_id: CurrentUserId, db: DbSession, response: Response) -> PeriodReport:
    response.headers["Cache-Control"] = "no-store"
    return get_period_report(db, user_id, year)
