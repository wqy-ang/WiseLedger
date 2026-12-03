from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field, StringConstraints, field_validator

TransactionKind = Literal["income", "expense"]
MAX_ID = 2**64 - 1
PositiveId = Annotated[int, Field(gt=0, le=MAX_ID)]
MAX_TAGS = 10
TagText = Annotated[str, StringConstraints(
    strip_whitespace=True, min_length=1, max_length=20, pattern=r"^[^,，\r\n]+$",
)]


def validate_positive_amount(value: str) -> str:
    if Decimal(value) <= 0:
        raise ValueError("Amount must be greater than zero.")
    return value


PositiveAmount = Annotated[
    str,
    StringConstraints(pattern=r"^[0-9]{1,10}(\.[0-9]{1,2})?$", max_length=13),
    AfterValidator(validate_positive_amount),
]


class TransactionWrite(BaseModel):
    kind: TransactionKind
    category_id: PositiveId
    amount: PositiveAmount
    occurred_on: date
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)] | None = None
    tags: list[TagText] = Field(default_factory=list, max_length=MAX_TAGS)

    @field_validator("tags")
    @classmethod
    def remove_duplicate_tags(cls, tags: list[str]) -> list[str]:
        return list(dict.fromkeys(tags))

    @field_validator("occurred_on", mode="before")
    @classmethod
    def validate_date_input(cls, value: object) -> str:
        if not isinstance(value, str) or len(value) != 10:
            raise ValueError("Use a date in YYYY-MM-DD format.")
        return value

    @field_validator("occurred_on")
    @classmethod
    def validate_date_range(cls, value: date) -> date:
        if value.year < 1000:
            raise ValueError("Date must be between years 1000 and 9999.")
        return value


class TransactionResponse(BaseModel):
    id: str
    kind: TransactionKind
    category_id: int
    category_name: str
    amount: Decimal
    occurred_on: date
    note: str | None
    tags: list[str]


class TransactionPage(BaseModel):
    items: list[TransactionResponse]
    total: int
    page: int
    page_size: int
