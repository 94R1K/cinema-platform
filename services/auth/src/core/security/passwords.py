from functools import partial

from core.exceptions import ConflictError
from pwdlib import PasswordHash
from starlette.concurrency import run_in_threadpool


password_hasher = PasswordHash.recommended()


async def hash_password(password: str | None) -> str:
    """Создать хеш пароля в отдельном потоке."""
    if password is None:
        raise ConflictError("password not be None")
    result: str = await run_in_threadpool(
        partial(password_hasher.hash, password),
    )
    return result


async def verify_password_and_update(
    password: str | None,
    password_hash: str | None,
) -> tuple[bool, str | None]:
    """Проверить пароль и обновить хеш при необходимости."""
    if password is None or password_hash is None:
        raise ConflictError("password or password_hash is None")
    result: tuple[bool, str | None] = await run_in_threadpool(
        partial(
            password_hasher.verify_and_update,
            password,
            password_hash,
        ),
    )
    return result
