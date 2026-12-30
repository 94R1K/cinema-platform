from db.postgres import Base
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column


class ShortLink(Base):
    __tablename__ = "short_link"

    full_url: Mapped[str] = mapped_column(
        String(),
        nullable=False,
        unique=True,
    )
    code: Mapped[str] = mapped_column(
        String(8),
        primary_key=True,
        nullable=False,
    )

    __table_args__ = {"schema": "short_link_service"}  # noqa: RUF012

    def __repr__(self) -> str:
        return f"<ShortLink {self.code}>"
