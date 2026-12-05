"""Initial relational schema for risk inventory, assessments and audit history."""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("users",sa.Column("id",sa.Integer(),primary_key=True),sa.Column("email",sa.String(320),nullable=False),sa.Column("name",sa.String(160),nullable=False),sa.Column("password_hash",sa.String(100),nullable=False),sa.Column("role",sa.String(24),nullable=False),sa.Column("active",sa.Boolean(),nullable=False),sa.Column("created_at",sa.DateTime(timezone=True),nullable=False))
    op.create_index("ix_users_email","users",["email"],unique=True)
    op.create_table("sessions",sa.Column("id",sa.Integer(),primary_key=True),sa.Column("token_hash",sa.String(64),nullable=False),sa.Column("user_id",sa.Integer(),sa.ForeignKey("users.id"),nullable=False),sa.Column("expires_at",sa.DateTime(timezone=True),nullable=False))
    op.create_index("ix_sessions_token_hash","sessions",["token_hash"],unique=True); op.create_index("ix_sessions_user_id","sessions",["user_id"])
    op.create_table("ai_systems",sa.Column("id",sa.Integer(),primary_key=True),sa.Column("name",sa.String(200),nullable=False),sa.Column("purpose",sa.Text(),nullable=False),sa.Column("owner",sa.String(160),nullable=False),sa.Column("business_unit",sa.String(160),nullable=False),sa.Column("model_provider",sa.String(200),nullable=False),sa.Column("data_categories",sa.Text(),nullable=False),sa.Column("deployment_type",sa.String(100),nullable=False),sa.Column("user_population",sa.Text(),nullable=False),sa.Column("criticality",sa.String(32),nullable=False),sa.Column("archived",sa.Boolean(),nullable=False),sa.Column("created_at",sa.DateTime(timezone=True),nullable=False))
    op.create_index("ix_ai_systems_name","ai_systems",["name"])
    op.create_table("assessments",sa.Column("id",sa.Integer(),primary_key=True),sa.Column("system_id",sa.Integer(),sa.ForeignKey("ai_systems.id"),nullable=False),sa.Column("version",sa.Integer(),nullable=False),sa.Column("status",sa.String(24),nullable=False),sa.Column("answers",sa.JSON(),nullable=False),sa.Column("impact",sa.Integer()),sa.Column("likelihood",sa.Integer()),sa.Column("result",sa.JSON()),sa.Column("submitted_at",sa.DateTime(timezone=True)),sa.Column("created_at",sa.DateTime(timezone=True),nullable=False),sa.Column("updated_at",sa.DateTime(timezone=True),nullable=False))
    op.create_index("ix_assessments_system_id","assessments",["system_id"])
    op.create_table("mitigations",sa.Column("id",sa.Integer(),primary_key=True),sa.Column("assessment_id",sa.Integer(),sa.ForeignKey("assessments.id"),nullable=False),sa.Column("title",sa.String(240),nullable=False),sa.Column("finding_id",sa.String(80),nullable=False),sa.Column("owner",sa.String(160),nullable=False),sa.Column("due_date",sa.String(20),nullable=False),sa.Column("status",sa.String(24),nullable=False),sa.Column("effectiveness",sa.Integer(),nullable=False),sa.Column("justification",sa.Text(),nullable=False),sa.Column("evidence_reference",sa.Text(),nullable=False),sa.Column("verified_by",sa.Integer(),sa.ForeignKey("users.id")),sa.Column("verified_at",sa.DateTime(timezone=True)))
    op.create_index("ix_mitigations_assessment_id","mitigations",["assessment_id"])
    op.create_table("audit_events",sa.Column("id",sa.Integer(),primary_key=True),sa.Column("user_id",sa.Integer(),sa.ForeignKey("users.id")),sa.Column("action",sa.String(100),nullable=False),sa.Column("entity_type",sa.String(60),nullable=False),sa.Column("entity_id",sa.String(80),nullable=False),sa.Column("reason",sa.Text(),nullable=False),sa.Column("created_at",sa.DateTime(timezone=True),nullable=False))


def downgrade():
    op.drop_table("audit_events"); op.drop_index("ix_mitigations_assessment_id",table_name="mitigations"); op.drop_table("mitigations")
    op.drop_index("ix_assessments_system_id",table_name="assessments"); op.drop_table("assessments")
    op.drop_index("ix_ai_systems_name",table_name="ai_systems"); op.drop_table("ai_systems")
    op.drop_index("ix_sessions_user_id",table_name="sessions"); op.drop_index("ix_sessions_token_hash",table_name="sessions"); op.drop_table("sessions")
    op.drop_index("ix_users_email",table_name="users"); op.drop_table("users")
