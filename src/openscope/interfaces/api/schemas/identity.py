"""Identity HTTP input contracts."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from openscope.identity.domain.policies import normalize_email


class EmailIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)

    @field_validator("email")
    @classmethod
    def email_valid(cls, value: str) -> str:
        """Apply the existing canonical identity email policy."""
        return normalize_email(value)


class Credentials(EmailIn):
    password: str = Field(min_length=12, max_length=256)
    totp_code: str | None = Field(default=None, max_length=32)


class Register(Credentials):
    workspace: str = Field(min_length=1, max_length=200)


class MemberIn(Credentials):
    role: Literal["admin", "member", "viewer"] = "member"


class InviteIn(EmailIn):
    role: Literal["admin", "member", "viewer"] = "member"


class PasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    totp_code: str | None = Field(default=None, max_length=32)


class ChangePassword(PasswordIn):
    new_password: str = Field(min_length=12, max_length=256)


class CodeIn(BaseModel):
    code: str = Field(min_length=6, max_length=32)


class TokenIn(BaseModel):
    token: str = Field(min_length=20, max_length=128)


class ResetIn(TokenIn):
    new_password: str = Field(min_length=12, max_length=256)
    totp_code: str | None = Field(default=None, max_length=32)
