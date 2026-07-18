"""
Auth dependencies: repository injection, current-user resolution, and RBAC guards.

Per Dependency Injection, API route handlers never construct repositories or
decode tokens themselves — they declare these dependencies and FastAPI wires
them up, keeping route handlers thin and easy to test in isolation.
"""

import uuid
from collections.abc import Callable

from fastapi import Depends, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.identity.entities import User
from src.domain.identity.exceptions import AccountInactiveError
from src.domain.identity.value_objects import Role
from src.exceptions.base import ForbiddenError, UnauthorizedError
from src.infrastructure.db.repositories.refresh_token_repository import (
    SqlAlchemyRefreshTokenRepository,
)
from src.infrastructure.db.repositories.user_repository import SqlAlchemyUserRepository
from src.infrastructure.db.session import get_db_session
from src.infrastructure.security.jwt_service import TokenType, decode_token

_bearer_scheme = HTTPBearer(
    scheme_name="BearerAuth",
    description="Access token obtained from POST /auth/login or /auth/refresh.",
)


def get_user_repository(session: AsyncSession = Depends(get_db_session)) -> SqlAlchemyUserRepository:
    """Provides a request-scoped UserRepository."""
    return SqlAlchemyUserRepository(session)


def get_refresh_token_repository(
    session: AsyncSession = Depends(get_db_session),
) -> SqlAlchemyRefreshTokenRepository:
    """Provides a request-scoped RefreshTokenRepository."""
    return SqlAlchemyRefreshTokenRepository(session)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Security(_bearer_scheme),
    user_repository: SqlAlchemyUserRepository = Depends(get_user_repository),
) -> User:
    """Resolves the authenticated user from the request's bearer access token.

    Args:
        credentials: The `Authorization: Bearer <token>` header, extracted by FastAPI.
        user_repository: Repository used to load the token's subject.

    Returns:
        The authenticated user's domain entity.

    Raises:
        UnauthorizedError: If the token is missing, invalid, expired, or of the wrong type.
        AccountInactiveError: If the account has since been deactivated.
    """
    payload = decode_token(credentials.credentials, expected_type=TokenType.ACCESS)

    user = await user_repository.get_by_id(payload.user_id)
    if user is None:
        raise UnauthorizedError("Invalid access token.")
    if not user.can_authenticate():
        raise AccountInactiveError()

    return user


def require_role(minimum_role: Role) -> Callable:
    """Builds a dependency that enforces a minimum RBAC role for a route.

    Usage:
        @router.get("/admin/stats", dependencies=[Depends(require_role(Role.ADMIN))])

    Args:
        minimum_role: The least-privileged role permitted to access the route.

    Returns:
        A FastAPI dependency function raising ForbiddenError for insufficient roles.
    """

    async def _dependency(current_user: User = Depends(get_current_user)) -> User:
        if not current_user.role.satisfies(minimum_role):
            raise ForbiddenError("You do not have permission to perform this action.")
        return current_user

    return _dependency


def get_current_user_id(current_user: User = Depends(get_current_user)) -> uuid.UUID:
    """Convenience dependency for routes that only need the caller's ID."""
    return current_user.id
