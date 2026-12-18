"""Administration: list, create and change accounts, and read the security log.

Accounts are never deleted, only deactivated, so the names recorded on saved results keep their meaning.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Path, Query, Request

from app import db
from app.schemas.auth import AuditEvent, User, UserCreate, UserUpdate
from app.schemas.common import error_responses
from app.services import auth

router = APIRouter(prefix="/api", tags=["users"], dependencies=[Depends(auth.require_admin)])


@router.get(
    "/users",
    response_model=list[User],
    summary="List accounts",
    description="Every account, oldest first. Administrators only.",
    responses=error_responses(401, 403),
)
def list_users() -> list[dict[str, Any]]:
    """Return every account."""
    return [auth.public_user(u) for u in db.list_users()]


@router.post(
    "/users",
    status_code=201,
    response_model=User,
    summary="Create an account",
    description="Creates an analyst or administrator account. Usernames are unique, ignoring case (409 when "
                "taken). The password must have 15 to 128 characters and must not be common, easily guessed or "
                "contain the username or name. Administrators only.",
    responses=error_responses(401, 403, 409, 422),
)
def create_user(body: UserCreate, request: Request, actor: dict = Depends(auth.require_admin)) -> dict[str, Any]:
    """Create an account (201)."""
    return auth.create_user(body.username, body.display_name, body.password, body.role, actor["username"],
                            auth.client_address(request))


@router.put(
    "/users/{user_id:int}",
    response_model=User,
    summary="Change an account",
    description="Changes the display name, role, active flag or password. Deactivating an account or setting "
                "its password ends its sessions. You cannot remove your own administrator role or deactivate "
                "yourself (409). Administrators only.",
    responses=error_responses(401, 403, 404, 409, 422),
)
def update_user(body: UserUpdate, request: Request, user_id: int = Path(ge=1, le=2**63 - 1),
                actor: dict = Depends(auth.require_admin)) -> dict[str, Any]:
    """Change an account and return it."""
    return auth.update_user(actor, user_id, body.model_dump(exclude_none=True), auth.client_address(request))


@router.get(
    "/audit",
    response_model=list[AuditEvent],
    summary="Security log",
    description="The latest security events, newest first: sign-ins (good, failed, blocked), sign-outs, password "
                "changes, account changes, refused admin actions and deleted results, with who, when and from "
                "which address. Passwords are never logged. Administrators only.",
    responses=error_responses(401, 403, 422),
)
def audit_log(limit: int = Query(default=100, ge=1, le=500)) -> list[dict[str, Any]]:
    """Return the latest security log entries."""
    return db.list_audit_events(limit)
