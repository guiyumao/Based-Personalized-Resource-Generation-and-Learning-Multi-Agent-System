"""Encrypted academic-system account bindings for direct timetable sync."""

from alembic import op
from common.models.jw_account import JwAccount

revision = "20261121_0044"
down_revision = "20261121_0043"
branch_labels = None
depends_on = None


def upgrade():
    JwAccount.__table__.create(op.get_bind(), checkfirst=True)


def downgrade():
    JwAccount.__table__.drop(op.get_bind(), checkfirst=True)
