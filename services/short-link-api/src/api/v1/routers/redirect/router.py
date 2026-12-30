from fastapi import APIRouter
from fastapi.responses import RedirectResponse
from services.dependencies import ShortLinkServiceDependency


redirect_router = APIRouter(
    prefix="",
    tags=["short_link"],
)


@redirect_router.get("/s/{code}")
async def redirect_by_code(
    code: str,
    short_link_service: ShortLinkServiceDependency,
):
    original_url = await short_link_service.get_full_link_by_code(code)
    return RedirectResponse(url=original_url, status_code=302)
