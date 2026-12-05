"""Store hash-checked assessment replay snapshots."""

from alembic import op
import sqlalchemy as sa

revision = "0003_replay"
down_revision = "0002_evidence"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("assessments", sa.Column("replay_snapshot", sa.JSON(), nullable=True))
    op.add_column("assessments", sa.Column("replay_hash", sa.String(64), nullable=True))


def downgrade():
    op.drop_column("assessments", "replay_hash")
    op.drop_column("assessments", "replay_snapshot")
