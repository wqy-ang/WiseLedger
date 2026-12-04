from typing import Literal

from pydantic import BaseModel, Field, SecretStr, field_validator


class LoginRequest(BaseModel):
    username: str
    password: SecretStr = Field(min_length=1, max_length=128)

    @field_validator("username", mode="before")
    @classmethod
    def normalize_username(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("Username must be a string.")
        username = value.strip()
        if not 3 <= len(username) <= 50 or not all(
            character.isalnum() or character in "_-" for character in username
        ):
            raise ValueError("Username format is invalid.")
        return username


class RegisterRequest(LoginRequest):
    password: SecretStr = Field(min_length=8, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: SecretStr = Field(min_length=1, max_length=128)
    new_password: SecretStr = Field(min_length=8, max_length=128)


AccountRole = Literal["user", "admin"]
ThemeName = Literal["teal", "blue", "violet", "amber"]


class AccountResponse(BaseModel):
    id: int
    username: str
    role: AccountRole
    theme: ThemeName = "teal"
