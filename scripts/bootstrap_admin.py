"""Create the configured first administrator once after database migration."""

from __future__ import annotations

import os

from common.db.bootstrap import ensure_default_admin
from common.db.session import SessionLocal
from common.models.learning import User


def main() -> None:
    for name in ("DEFAULT_ADMIN_USERNAME", "DEFAULT_ADMIN_PASSWORD"):
        if not os.getenv(name):
            raise SystemExit(f"Missing required environment variable: {name}")
    with SessionLocal() as db:
        existing = db.query(User).filter(User.username == os.environ["DEFAULT_ADMIN_USERNAME"]).first()
        if existing is not None:
            if existing.role != "admin":
                raise SystemExit("Bootstrap username already belongs to a non-administrator; choose a different username.")
            print("Administrator already exists; existing credentials preserved.")
            return
        ensure_default_admin(db)
    print("Initial administrator is ready.")


if __name__ == "__main__":
    main()
