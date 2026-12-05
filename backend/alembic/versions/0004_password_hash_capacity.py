"""Allow the full encoded scrypt password hash."""

import sqlalchemy as sa

from alembic import op

revision = "0004_password_hash"
down_revision = "0003_replay"
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column(
        "users",
        "password_hash",
        existing_type=sa.String(length=100),
        type_=sa.String(length=255),
        existing_nullable=False,
    )


def downgrade():
    op.alter_column(
        "users",
        "password_hash",
        existing_type=sa.String(length=255),
        type_=sa.String(length=100),
        existing_nullable=False,
    )
