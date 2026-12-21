from typing import Any
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


SCHEMA = "notifications"
CHANNELS_CHECK = (
    "cardinality(channels) > 0 AND "
    "channels <@ ARRAY['email', 'websocket', 'push']::text[]"
)


class Base(DeclarativeBase):
    metadata = sa.MetaData(schema=SCHEMA)


class TemplateVersion(Base):
    __tablename__ = "template_versions"
    __table_args__ = (
        sa.UniqueConstraint("template_id", "version"),
        sa.CheckConstraint("version > 0", name="positive_version"),
        sa.Index(
            "uq_active_template_version",
            "template_id",
            unique=True,
            postgresql_where=sa.text("is_active"),
        ),
    )

    id: Mapped[UUID] = mapped_column(
        primary_key=True, server_default=sa.func.gen_random_uuid()
    )
    template_id: Mapped[UUID] = mapped_column(server_default=sa.func.gen_random_uuid())
    name: Mapped[str] = mapped_column(sa.Text)
    version: Mapped[int] = mapped_column(server_default="1")
    subject: Mapped[str] = mapped_column(sa.Text)
    body: Mapped[str] = mapped_column(sa.Text)
    email_html: Mapped[str | None] = mapped_column(sa.Text)
    is_active: Mapped[bool] = mapped_column(server_default=sa.true())


class OperationType(Base):
    __tablename__ = "operation_types"
    __table_args__ = (sa.CheckConstraint(CHANNELS_CHECK, name="operation_channels"),)

    id: Mapped[UUID] = mapped_column(
        primary_key=True, server_default=sa.func.gen_random_uuid()
    )
    name: Mapped[str] = mapped_column(sa.Text, unique=True)
    template_version_id: Mapped[UUID] = mapped_column(
        sa.ForeignKey(TemplateVersion.id), unique=True
    )
    channels: Mapped[list[str]] = mapped_column(ARRAY(sa.Text))


class MailingTask(Base):
    __tablename__ = "mailing_tasks"
    __table_args__ = (
        sa.CheckConstraint(CHANNELS_CHECK, name="task_channels"),
        sa.CheckConstraint(
            "status IN ('created', 'in_progress', 'completed', 'cancelled')",
            name="task_status",
        ),
    )

    # Идентификатор заявки request_id приходит от отправителя.
    id: Mapped[UUID] = mapped_column(primary_key=True)
    template_version_id: Mapped[UUID] = mapped_column(sa.ForeignKey(TemplateVersion.id))
    channels: Mapped[list[str]] = mapped_column(ARRAY(sa.Text))
    data: Mapped[dict[str, Any]] = mapped_column(
        JSONB, server_default=sa.text("'{}'::jsonb")
    )
    status: Mapped[str] = mapped_column(sa.Text, server_default="created")


class Delivery(Base):
    __tablename__ = "deliveries"
    __table_args__ = (
        sa.UniqueConstraint("task_id", "user_id", "channel"),
        sa.CheckConstraint(
            "channel IN ('email', 'websocket', 'push')", name="delivery_channel"
        ),
        sa.CheckConstraint(
            "status IN ('created', 'sent', 'failed')", name="delivery_status"
        ),
        sa.CheckConstraint("attempt_number >= 0", name="nonnegative_attempt_number"),
    )

    id: Mapped[UUID] = mapped_column(
        primary_key=True, server_default=sa.func.gen_random_uuid()
    )
    task_id: Mapped[UUID] = mapped_column(sa.ForeignKey(MailingTask.id))
    user_id: Mapped[UUID]
    channel: Mapped[str] = mapped_column(sa.Text)
    status: Mapped[str] = mapped_column(sa.Text, server_default="created")
    error: Mapped[str | None] = mapped_column(sa.Text)
    attempt_number: Mapped[int] = mapped_column(server_default="0")


class TemplateTag(Base):
    __tablename__ = "template_tags"

    name: Mapped[str] = mapped_column(sa.Text, primary_key=True)
    source: Mapped[str] = mapped_column(sa.Text)
    api_method: Mapped[str] = mapped_column(sa.Text)
    field_path: Mapped[str] = mapped_column(sa.Text)
