"""Request and response models of the sign-in and account endpoints. Passwords only ever appear in requests."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Role = Literal["analyst", "admin"]
Username = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=40,
                                            pattern=r"^[A-Za-z0-9._-]+$")]
DisplayName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
# Length and content rules are checked by the service (15 to 128, NIST SP 800-63B), so the message is the
# same everywhere; this only caps the size of the request.
Password = Annotated[str, StringConstraints(max_length=200)]


class LoginRequest(BaseModel):
    """A username and password."""

    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {
        "username": "analyst", "password": "orange kettle under rain"}})

    username: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    password: Password = Field(min_length=1)


class User(BaseModel):
    """An account as the API shows it (never with its password)."""

    model_config = ConfigDict(json_schema_extra={"example": {
        "id": 2, "username": "analyst", "display_name": "Demo Analyst", "role": "analyst", "active": True,
        "created_at": "2026-11-13T09:00:00Z"}})

    id: int
    username: str
    display_name: str
    role: Role
    active: bool
    created_at: str


class PasswordChange(BaseModel):
    """The signed-in user's current password and a new one."""

    model_config = ConfigDict(extra="forbid")

    current_password: Password = Field(min_length=1)
    new_password: Password = Field(description="15 to 128 characters; not common or easily guessed.")


class UserCreate(BaseModel):
    """A new account, created by an administrator."""

    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {
        "username": "nghi", "display_name": "Chau Chanh Nghi", "password": "orange kettle under rain",
        "role": "analyst"}})

    username: Username = Field(description="3 to 40 letters, digits, dots, dashes or underscores. Not "
                                           "case-sensitive when signing in.")
    display_name: DisplayName
    password: Password = Field(description="15 to 128 characters; not common or easily guessed, and "
                                           "without the username or name.")
    role: Role = "analyst"


class UserUpdate(BaseModel):
    """Changes to an account; leave out what stays the same."""

    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {"active": False}})

    display_name: DisplayName | None = None
    role: Role | None = None
    active: bool | None = None
    password: Password | None = Field(default=None, description="A new password (15 to 128 characters). Ends the "
                                                                 "account's current logins.")


class AuditEvent(BaseModel):
    """One entry of the security log."""

    model_config = ConfigDict(json_schema_extra={"example": {
        "id": 42, "at": "2026-11-17T09:15:02Z", "event": "sign_in_failed", "actor": None, "target": "ana",
        "address": "127.0.0.1", "details": "wrong password"}})

    id: int
    at: str = Field(description="UTC time, `YYYY-MM-DDTHH:MM:SSZ`.")
    event: str = Field(description="`sign_in`, `sign_in_failed`, `sign_in_blocked`, `sign_out`, `password_changed`, "
                                   "`password_change_failed`, `user_created`, `user_updated`, `forbidden` or "
                                   "`prediction_deleted`.")
    actor: str | None = Field(description="Username of whoever acted, when known.")
    target: str | None = Field(description="The account, path or result the event is about.")
    address: str | None = Field(description="The caller's network address.")
    details: str
