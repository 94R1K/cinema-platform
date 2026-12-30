from typing import Annotated

from core.repositories.short_link import ShortLinkRepositoriesABC
from core.services.short_link import ShortLinkServiceABC
from fastapi import Depends
from repositories.dependencies import get_short_link_repository

from .short_link import ShortLinkService


def get_short_link_service(
    repositories: Annotated[
        ShortLinkRepositoriesABC, Depends(get_short_link_repository)
    ],
) -> ShortLinkServiceABC:
    return ShortLinkService(repositories=repositories)


ShortLinkServiceDependency = Annotated[
    ShortLinkServiceABC, Depends(get_short_link_service)
]
