"""Sign-in endpoints: sign in, sign out, who am I, change my password.

``login`` and ``logout`` are open to everyone (``main.py`` leaves this router public); ``me`` and ``password``
check the session themselves.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request, Response

from app.schemas.auth import LoginRequest, PasswordChange, User
from app.schemas.common import error_responses
from app.services import auth

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _set_cookie(response: Response, request: Request, token: str) -> None:
    """Put the session token in an HttpOnly, SameSite=Lax cookie that lasts as long as the session may.

    Path ``/`` and no domain, as the ``__Host-`` prefix requires when the cookie is Secure (HTTPS).
    """
    settings = request.app.state.settings
    response.set_cookie(auth.cookie_name(settings.cookie_secure), token,
                        max_age=int(settings.session_max_hours * 3600), httponly=True, samesite="lax",
                        secure=settings.cookie_secure, path="/")


@router.post(
    "/login",
    response_model=User,
    summary="Sign in",
    description="Checks the username (not case-sensitive) and password. On success the session is set in an "
                "`HttpOnly`, `SameSite=Lax` cookie, which the browser sends with every later request; the token "
                "is never in the body. A wrong username, a wrong password and a deactivated account give the "
                "same 401. Repeated failures give 429: 5 for one username from one address, 20 from one address, "
                "or 50 for one username, each within 15 minutes.",
    responses=error_responses(401, 422, 429),
)
def login(body: LoginRequest, request: Request, response: Response) -> dict[str, Any]:
    """Sign in and set the session cookie."""
    user, token = auth.login(body.username, body.password, request.app.state.settings.session_hours,
                             auth.client_address(request))
    _set_cookie(response, request, token)
    return user


@router.post(
    "/logout",
    status_code=204,
    summary="Sign out",
    description="Ends the current session on the server and clears the cookie. Safe to call when not signed in.",
    responses=error_responses(),
)
def logout(request: Request) -> Response:
    """End the session (204)."""
    auth.logout(auth.session_token(request), auth.client_address(request))
    response = Response(status_code=204)
    for name, secure in ((auth.COOKIE_NAME, False), (auth.SECURE_COOKIE_NAME, True)):
        response.delete_cookie(name, path="/", httponly=True, samesite="lax", secure=secure)
    return response


@router.get(
    "/me",
    response_model=User,
    summary="The signed-in account",
    description="Returns the account behind the session cookie, or 401 when nobody is signed in. The front end "
                "calls this on start-up to decide whether to show the sign-in page.",
    responses=error_responses(401),
)
def me(user: dict = Depends(auth.require_user)) -> dict[str, Any]:
    """Return the signed-in account."""
    return auth.public_user(user)


@router.put(
    "/password",
    status_code=204,
    summary="Change my password",
    description="Needs the current password. The new one must have 15 to 128 characters and must not be a common "
                "or easily guessed password or contain the username. Every other session of this account ends; "
                "this one stays signed in.",
    responses=error_responses(401, 422),
)
def change_password(body: PasswordChange, request: Request, user: dict = Depends(auth.require_user)) -> Response:
    """Change the signed-in user's password (204)."""
    auth.change_own_password(user, body.current_password, body.new_password, auth.session_token(request),
                             auth.client_address(request))
    return Response(status_code=204)
