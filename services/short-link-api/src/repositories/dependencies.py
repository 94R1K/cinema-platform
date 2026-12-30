from core.repositories.short_link import ShortLinkRepositoriesABC
from db.dependencies import PostgresSession

from .short_link import ShortLinkRepositories


def get_short_link_repository(
    session: PostgresSession,
) -> ShortLinkRepositoriesABC:
    return ShortLinkRepositories(db=session)
