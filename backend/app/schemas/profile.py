from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field

from .auth import ThemeName


class ThemePreference(BaseModel):
    theme: ThemeName


class SavingsGoalWrite(BaseModel):
    target_amount: Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
    saved_amount: Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
    deadline: Annotated[date, Field(ge=date(1000, 1, 1))]


class SavingsGoalResponse(SavingsGoalWrite):
    remaining_amount: Decimal
    progress_percent: Decimal
