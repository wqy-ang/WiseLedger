from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints

from .transaction import PositiveAmount, TransactionKind, TransactionResponse

MonthKey = Annotated[str, StringConstraints(pattern=r"^[1-9][0-9]{3}-(0[1-9]|1[0-2])$")]
YearKey = Annotated[str, StringConstraints(pattern=r"^[1-9][0-9]{3}$")]
BudgetStatus = Literal["unset", "normal", "warning", "reached", "exceeded"]


class BudgetWrite(BaseModel):
    amount: PositiveAmount


class BudgetSummary(BaseModel):
    month: MonthKey
    amount: Decimal | None
    spent: Decimal
    remaining: Decimal | None
    used_percent: Decimal | None
    status: BudgetStatus


class CategoryTotal(BaseModel):
    category_id: str
    name: str
    kind: TransactionKind
    amount: Decimal
    count: int


class ReportTotals(BaseModel):
    income: Decimal
    expense: Decimal
    balance: Decimal
    record_count: int
    categories: list[CategoryTotal]


class MonthlySummary(ReportTotals):
    month: MonthKey
    recent: list[TransactionResponse]
    budget: BudgetSummary


class TrendPoint(BaseModel):
    period: str
    income: Decimal
    expense: Decimal


class PeriodReport(ReportTotals):
    period: MonthKey | YearKey
    trend: list[TrendPoint]
