"""Production bootstrap must not reset or elevate an existing account."""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from common.models.learning import User
from scripts import bootstrap_admin


@pytest.mark.parametrize("role", ["admin", "student"])
def test_existing_account_is_preserved(monkeypatch, role):
    engine = create_engine("sqlite://")
    User.__table__.create(engine)
    with Session(engine) as db:
        db.add(User(username="bootstrap-existing", password_hash="preserve-hash", role=role,
                    email="preserve@example.test"))
        db.commit()
    monkeypatch.setenv("DEFAULT_ADMIN_USERNAME", "bootstrap-existing")
    monkeypatch.setenv("DEFAULT_ADMIN_PASSWORD", "replacement-password")
    monkeypatch.setattr(bootstrap_admin, "SessionLocal", lambda: Session(engine))
    if role == "admin":
        bootstrap_admin.main()
    else:
        with pytest.raises(SystemExit, match="non-administrator"):
            bootstrap_admin.main()
    with Session(engine) as db:
        account = db.query(User).one()
        assert (account.password_hash, account.role, account.email) == (
            "preserve-hash", role, "preserve@example.test")
    engine.dispose()
