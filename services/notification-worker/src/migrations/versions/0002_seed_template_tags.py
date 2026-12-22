"""Начальный перечень тегов редактора шаблонов."""

import sqlalchemy as sa
from alembic import op


revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

tags = sa.table(
    "template_tags",
    sa.column("name", sa.Text),
    sa.column("source", sa.Text),
    sa.column("api_method", sa.Text),
    sa.column("field_path", sa.Text),
    schema="notifications",
)

initial_tags = [
    {
        "name": "first_name",
        "source": "auth",
        "api_method": "get_profile",
        "field_path": "first_name",
    },
    {
        "name": "last_name",
        "source": "auth",
        "api_method": "get_profile",
        "field_path": "last_name",
    },
    {
        "name": "film_title",
        "source": "content",
        "api_method": "get_film",
        "field_path": "title",
    },
]


def upgrade() -> None:
    op.bulk_insert(tags, initial_tags)


def downgrade() -> None:
    names = [tag["name"] for tag in initial_tags]
    op.execute(tags.delete().where(tags.c.name.in_(names)))
