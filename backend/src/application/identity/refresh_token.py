"""
Use case: refresh an access token using a valid refresh token.

Implements refresh token rotation: each use of a refresh token revokes it
and issues a brand new one. This bounds the damage from a leaked refresh
token — it can be used at most once before the rotation invalidates it, and
if the legitimate owner's next rotation fails against an already-revoked
token, that's a strong signal of token theft (a detection hook we can wire
up to alerting in Phase 9).
"""

from src.application.identity.dto import AuthTokens
from src.domain.identity.entities import RefreshToken
from src.domain.identity.exceptions import AccountInactiveError, InvalidRefreshTokenError
from src.domain.identity.repositories import RefreshTokenRepository, UserRepository
from src.infrastructure.security.jwt_service import (
    TokenType,
    create_access_token,
    create_refresh_token,
    decode_token,
)


class RefreshTokenUseCase:
    """Verifies a refresh token, rotates it, and issues a new token pair."""

    def __init__(
        self,
        user_repository: UserRepository,
        refresh_token_repository: RefreshTokenRepository,
    ) -> None:
        """Initializes the use case.

        Args:
            user_repository: Repository for reading User entities.
            refresh_token_repository: Repository for tracking issued refresh tokens.
        """
        self._user_repository = user_repository
        self._refresh_token_repository = refresh_token_repository

    async def execute(self, refresh_token: str) -> AuthTokens:
        """Validates a refresh token and issues a rotated token pair.

        Args:
            refresh_token: The refresh token JWT presented by the client.

        Returns:
            A brand new access/refresh token pair.

        Raises:
            InvalidRefreshTokenError: If the token is malformed, expired,
                revoked, or already used (rotation makes reuse invalid).
            AccountInactiveError: If the associated account has since been deactivated.
        """
        payload = decode_token(refresh_token, expected_type=TokenType.REFRESH)

        stored = await self._refresh_token_repository.get_by_jti(payload.jti)
        if stored is None or not stored.is_active():
            raise InvalidRefreshTokenError()

        user = await self._user_repository.get_by_id(payload.user_id)
        if user is None:
            raise InvalidRefreshTokenError()
        if not user.can_authenticate():
            raise AccountInactiveError()

        await self._refresh_token_repository.revoke(payload.jti)

        new_access_token = create_access_token(user.id)
        new_refresh_token, new_jti, new_expires_at = create_refresh_token(user.id)
        await self._refresh_token_repository.add(
            RefreshToken(jti=new_jti, user_id=user.id, expires_at=new_expires_at)
        )

        return AuthTokens(access_token=new_access_token, refresh_token=new_refresh_token)
