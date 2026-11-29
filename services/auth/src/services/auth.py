from typing import TYPE_CHECKING
from uuid import UUID

import jwt
from core.exceptions import (
    InvalidCredentialsError,
    InvalidRefreshTokenError,
    NotFoundError,
    UserInactiveError,
)
from core.repositories import UserRepositoryABC
from core.security import hash_password, verify_password_and_update
from core.services import (
    AuthServiceABC,
    OAuthProviderABC,
    OAuthServiceABC,
    RolesServiceABC,
)
from pydantic import ValidationError
from schemas import AuthenticatedUser, LoginResponse


if TYPE_CHECKING:
    from core.dto import RefreshTokenClaims, TokenPair
    from models import User
    from schemas import OAuthUserCreate, UserCreate, UserInDB, UserLogin

    from services.token import TokenService


class AuthService(AuthServiceABC):
    def __init__(
        self,
        db: UserRepositoryABC,
        token_service: TokenService,
        roles_service: RolesServiceABC,
    ):
        self._db = db
        self._token_service = token_service
        self._roles_service = roles_service

    async def create_user(self, user: UserCreate) -> UserInDB:
        hashed_password = await hash_password(user.password)
        user_with_hash = user.model_copy(update={"password": hashed_password})

        return await self._db.create_user(user=user_with_hash)

    async def login(
        self,
        *,
        user_data: UserLogin,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> LoginResponse:
        try:
            user: User = await self._db.get_user_by_login(login=user_data.login)
        except NotFoundError:
            raise InvalidCredentialsError(
                "Неверный логин или пароль"
            ) from NotFoundError

        if not user.is_active:
            raise UserInactiveError("Пользователь деактивирован")

        if not user_data.password:
            raise InvalidCredentialsError("Неверный логин или пароль")

        is_valid, updated_password_hash = await verify_password_and_update(
            user_data.password,
            user.password,
        )
        if not is_valid:
            raise InvalidCredentialsError("Неверный логин или пароль")

        if updated_password_hash is not None:
            await self._db.update_password_hash(
                user_id=user.id,
                password_hash=updated_password_hash,
            )

        await self._db.create_login_history(
            user_id=user.id,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        tokens = await self._token_service.get_tokens(user_id=user.id)

        roles = await self._roles_service.get_roles_by_user_id(user.id)

        return LoginResponse(
            **tokens.model_dump(),
            user=AuthenticatedUser(
                id=user.id,
                login=user.login,
                first_name=user.first_name,
                last_name=user.last_name,
                is_active=user.is_active,
                roles=[role.name for role in roles],
            ),
        )

    async def refresh_tokens(self, refresh_token: str) -> TokenPair:
        error_message = "Недействительный или просроченный токен обновления"
        try:
            claims: RefreshTokenClaims = self._token_service.decode_refresh_token(
                refresh_token
            )
        except jwt.PyJWTError, ValidationError:
            raise InvalidRefreshTokenError(error_message) from None
        try:
            user_id: UUID = UUID(claims.user_id)
        except ValueError:
            raise InvalidRefreshTokenError(error_message) from ValueError

        user: User = await self._db.get_user_by_id(user_id=user_id)
        if not user.is_active:
            raise UserInactiveError("Пользователь деактивирован")

        return await self._token_service.refresh_tokens(
            claims=claims,
        )

    async def logout(self, user_id: str, session_id: str) -> None:
        await self._token_service.revoke_session(
            user_id=user_id,
            session_id=session_id,
        )

    async def logout_all_except_current(
        self, user_id: str, current_session_id: str
    ) -> None:
        await self._token_service.revoke_other_sessions(
            user_id=user_id,
            current_session_id=current_session_id,
        )

    async def logout_all(self, user_id: str) -> None:
        await self._token_service.revoke_all_user_tokens(user_id=user_id)


class OAuthService(OAuthServiceABC):
    def __init__(self, db, token_service, provider: OAuthProviderABC):
        self._db = db
        self._token_service = token_service
        self._provider = provider

    async def _get_or_create_user(self, user: OAuthUserCreate) -> User:
        try:
            user.login = f"{user.login}_{self._provider.name}"
            return await self._db.get_oauth_user(
                login=user.login, provider=self._provider.name, provider_uid=user.id
            )
        except NotFoundError:
            return await self._db.create_oauth_user(
                user=user, provider=self._provider.name
            )

    def get_login_url(self, state: str) -> str:
        return self._provider.get_login_url(state)

    async def login(self, *, code: str, ip_address=None, user_agent=None) -> TokenPair:
        user_info = await self._provider.get_user_info(code)
        user = await self._get_or_create_user(user_info)

        if not user.is_active:
            raise UserInactiveError("Пользователь деактивирован")

        await self._db.create_login_history(
            user_id=user.id,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        return await self._token_service.get_tokens(user_id=user.id)
