from api.dependencies import UserDependency
from core.schemas import LinkData, ShortLink
from fastapi import APIRouter
from services.dependencies import ShortLinkServiceDependency


short_link_router = APIRouter(
    prefix="/api/v1",
    tags=["short_link"],
)


@short_link_router.post("/links", response_model=ShortLink)
async def create_short_link(
    link_data: LinkData,
    user: UserDependency,  # noqa: ARG001
    short_link_service: ShortLinkServiceDependency,
) -> ShortLink:
    return await short_link_service.create_short_code(link_data.url)
