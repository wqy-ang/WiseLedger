from datetime import datetime

from pydantic import BaseModel


class RegisteredUser(BaseModel):
    id: str
    username: str
    created_at: datetime
    is_deleted: bool


class RegisteredUserPage(BaseModel):
    items: list[RegisteredUser]
    total: int
    page: int
    page_size: int
