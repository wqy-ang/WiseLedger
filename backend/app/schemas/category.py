from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from .transaction import TransactionKind


class CategoryRename(BaseModel):
    name: Annotated[str, StringConstraints(
        strip_whitespace=True, min_length=1, max_length=50, pattern=r"^[^\r\n]+$",
    )]


class CategoryCreate(CategoryRename):
    kind: TransactionKind


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    kind: TransactionKind
    is_custom: bool
