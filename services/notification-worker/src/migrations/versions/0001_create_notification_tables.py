"""Создание таблиц уведомлений."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "template_tags",
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("api_method", sa.Text(), nullable=False),
        sa.Column("field_path", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("name"),
        schema="notifications",
    )
    op.create_table(
        "template_versions",
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column(
            "template_id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("subject", sa.Text(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("email_html", sa.Text(), nullable=True),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.CheckConstraint("version > 0", name="positive_version"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("template_id", "version"),
        schema="notifications",
    )
    op.create_index(
        "uq_active_template_version",
        "template_versions",
        ["template_id"],
        unique=True,
        schema="notifications",
        postgresql_where=sa.text("is_active"),
    )
    op.create_table(
        "mailing_tasks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("template_version_id", sa.Uuid(), nullable=False),
        sa.Column("channels", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column(
            "data",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("status", sa.Text(), server_default="created", nullable=False),
        sa.CheckConstraint(
            "cardinality(channels) > 0 AND "
            "channels <@ ARRAY['email', 'websocket', 'push']::text[]",
            name="task_channels",
        ),
        sa.CheckConstraint(
            "status IN ('created', 'in_progress', 'completed', 'cancelled')",
            name="task_status",
        ),
        sa.ForeignKeyConstraint(
            ["template_version_id"],
            ["notifications.template_versions.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        schema="notifications",
    )
    op.create_table(
        "operation_types",
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("template_version_id", sa.Uuid(), nullable=False),
        sa.Column("channels", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.CheckConstraint(
            "cardinality(channels) > 0 AND "
            "channels <@ ARRAY['email', 'websocket', 'push']::text[]",
            name="operation_channels",
        ),
        sa.ForeignKeyConstraint(
            ["template_version_id"],
            ["notifications.template_versions.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
        sa.UniqueConstraint("template_version_id"),
        schema="notifications",
    )
    op.create_table(
        "deliveries",
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("task_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("channel", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), server_default="created", nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("attempt_number", sa.Integer(), server_default="0", nullable=False),
        sa.CheckConstraint(
            "channel IN ('email', 'websocket', 'push')", name="delivery_channel"
        ),
        sa.CheckConstraint(
            "status IN ('created', 'sent', 'failed')", name="delivery_status"
        ),
        sa.CheckConstraint("attempt_number >= 0", name="nonnegative_attempt_number"),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["notifications.mailing_tasks.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("task_id", "user_id", "channel"),
        schema="notifications",
    )


def downgrade() -> None:
    op.drop_table("deliveries", schema="notifications")
    op.drop_table("operation_types", schema="notifications")
    op.drop_table("mailing_tasks", schema="notifications")
    op.drop_index(
        "uq_active_template_version",
        table_name="template_versions",
        schema="notifications",
        postgresql_where=sa.text("is_active"),
    )
    op.drop_table("template_versions", schema="notifications")
    op.drop_table("template_tags", schema="notifications")
