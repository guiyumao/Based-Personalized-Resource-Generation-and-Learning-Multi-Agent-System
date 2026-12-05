"""Student academic profile for the timetable import experience."""

from alembic import op
from common.models.student_academic import StudentAcademicProfile

revision = "20261121_0043"
down_revision = "20261022_0042"
branch_labels = None
depends_on = None


def upgrade():
    StudentAcademicProfile.__table__.create(op.get_bind(), checkfirst=True)


def downgrade():
    StudentAcademicProfile.__table__.drop(op.get_bind(), checkfirst=True)
