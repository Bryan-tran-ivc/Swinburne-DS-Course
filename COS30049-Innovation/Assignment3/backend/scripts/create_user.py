"""Create a FraudLens account from the command line (the way to make the first administrator).

Run from the ``backend`` folder with the virtual environment's Python:

    python scripts/create_user.py admin --name "Team Admin" --role admin
    python scripts/create_user.py analyst --name "Demo Analyst"

The password is asked for twice and never shown. For an unattended set-up, put it in the environment variable
``FRAUDLENS_NEW_PASSWORD`` instead; it is never accepted as a command-line argument, because those are visible to
other programs and saved in the shell history. The account goes into the database in ``FRAUDLENS_DATABASE_URL``
(``backend/.env``). The same password rules as in the app apply (15 to 128 characters, not common or guessable).
"""

from __future__ import annotations

import argparse
import getpass
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # make `app` importable when run as a script

from app import db  # noqa: E402
from app.config import Settings  # noqa: E402
from app.errors import ApiError  # noqa: E402
from app.services import auth  # noqa: E402


def read_password() -> str:
    """The new password from FRAUDLENS_NEW_PASSWORD, or typed twice without echo."""
    password = os.environ.get("FRAUDLENS_NEW_PASSWORD")
    if password:
        return password
    first = getpass.getpass(f"Password ({auth.PASSWORD_MIN} to {auth.PASSWORD_MAX} characters; a few unrelated "
                            "words work well): ")
    if first != getpass.getpass("Type it again: "):
        sys.exit("The two passwords are different. Nothing was created.")
    return first


def main() -> None:
    """Parse the arguments and create the account."""
    parser = argparse.ArgumentParser(description="Create a FraudLens account.")
    parser.add_argument("username", help="3 to 40 letters, digits, dots, dashes or underscores")
    parser.add_argument("--name", required=True, help="display name shown in the app")
    parser.add_argument("--role", choices=auth.ROLES, default="analyst")
    args = parser.parse_args()

    if not (3 <= len(args.username) <= 40 and all(c.isalnum() or c in "._-" for c in args.username)):
        sys.exit("The username must be 3 to 40 letters, digits, dots, dashes or underscores.")
    settings = Settings.from_env()
    try:
        db.configure(settings.database_url, settings.db_schema)
    except Exception as error:  # noqa: BLE001 - show a short reason instead of a traceback
        sys.exit(f"Cannot reach the database: {type(error).__name__}. Check FRAUDLENS_DATABASE_URL in backend/.env.")
    try:
        user = auth.create_user(args.username, args.name, read_password(), args.role, actor="command line")
    except ApiError as error:
        details = "; ".join(f["message"] for f in error.fields or [])
        sys.exit(f"Not created: {error.message} {details}".strip())
    finally:
        db.close()
    print(f"Created {user['role']} '{user['username']}'.")


if __name__ == "__main__":
    main()
