"""
Use case: log out, revoking the current session's refresh token.
"""

import uuid

from src.domain.identity.repositories import RefreshTokenRepository
from src.infrastructure.security.jwt_service import TokenType, decode_token


class LogoutUseCase:
    """Revokes a refresh token so it can no longer be used to obtain new access tokens."""

    def __init__(self, refresh_token_repository: RefreshTokenRepository) -> None:
        """Initializes the use case.

        Args:
            refresh_token_repository: Repository for tracking issued refresh tokens.
        """
        self._refresh_token_repository = refresh_token_repository

    async def execute(self, refresh_token: str) -> None:
        """Revokes the given refresh token.

        Args:
            refresh_token: The refresh token JWT to revoke.

        Raises:
            InvalidRefreshTokenError: If the token is malformed or already expired.
        """
        payload = decode_token(refresh_token, expected_type=TokenType.REFRESH)
        await self._refresh_token_repository.revoke(payload.jti)

    async def execute_all_devices(self, user_id: uuid.UUID) -> None:
        """Revokes every active refresh token for a user ("log out everywhere").

        Args:
            user_id: The user whose sessions should all be terminated.
        """
        await self._refresh_token_repository.revoke_all_for_user(user_id)
