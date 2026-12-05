"""Add evidence lineage and versioned system components."""
from alembic import op
import sqlalchemy as sa

revision = "0002_evidence"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("assessments", sa.Column("components_snapshot", sa.JSON(), nullable=True))
    op.create_table(
        "system_components",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("system_id", sa.Integer(), sa.ForeignKey("ai_systems.id"), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("component_type", sa.String(40), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("version_label", sa.String(160), nullable=False),
        sa.Column("provider", sa.String(200), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_system_components_system_id", "system_components", ["system_id"])
    op.create_table(
        "component_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("component_id", sa.Integer(), sa.ForeignKey("system_components.id"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("action", sa.String(32), nullable=False),
        sa.Column("before_json", sa.JSON(), nullable=True),
        sa.Column("after_json", sa.JSON(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_component_events_component_id", "component_events", ["component_id"])
    op.create_table(
        "evidence_records",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("system_id", sa.Integer(), sa.ForeignKey("ai_systems.id"), nullable=False),
        sa.Column("component_id", sa.Integer(), sa.ForeignKey("system_components.id"), nullable=True),
        sa.Column("question_id", sa.String(32), nullable=True),
        sa.Column("title", sa.String(240), nullable=False),
        sa.Column("source_type", sa.String(40), nullable=False),
        sa.Column("source_reference", sa.Text(), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("valid_until", sa.String(10), nullable=True),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("review_note", sa.Text(), nullable=False),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("reviewed_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_evidence_records_system_id", "evidence_records", ["system_id"])
    op.create_index("ix_evidence_records_component_id", "evidence_records", ["component_id"])
    op.create_index("ix_evidence_records_question_id", "evidence_records", ["question_id"])


def downgrade():
    op.drop_index("ix_evidence_records_question_id", table_name="evidence_records")
    op.drop_index("ix_evidence_records_component_id", table_name="evidence_records")
    op.drop_index("ix_evidence_records_system_id", table_name="evidence_records")
    op.drop_table("evidence_records")
    op.drop_index("ix_component_events_component_id", table_name="component_events")
    op.drop_table("component_events")
    op.drop_index("ix_system_components_system_id", table_name="system_components")
    op.drop_table("system_components")
    op.drop_column("assessments", "components_snapshot")
