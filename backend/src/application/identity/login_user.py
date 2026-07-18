"""
Use case: authenticate a user (login), including MFA verification.
"""

from datetime import datetime, timezone

from src.application.identity.dto import AuthTokens, LoginInput
from src.domain.identity.entities import RefreshToken
from src.domain.identity.exceptions import (
    AccountInactiveError,
    InvalidCredentialsError,
    InvalidMfaCodeError,
    MfaRequiredError,
)
from src.domain.identity.repositories import RefreshTokenRepository, UserRepository
from src.domain.identity.value_objects import Email
from src.infrastructure.security.jwt_service import create_access_token, create_refresh_token
from src.infrastructure.security.password_hasher import verify_password
from src.infrastructure.security.totp_service import verify_totp_code


class LoginUseCase:
    """Verifies credentials (and MFA, if enabled) and issues a token pair.

    Deliberately raises the same `InvalidCredentialsError` for "no such
    email" and "wrong password" so failed-login responses never reveal
    which emails are registered.
    """

    def __init__(
        self,
        user_repository: UserRepository,
        refresh_token_repository: RefreshTokenRepository,
    ) -> None:
        """Initializes the use case.

        Args:
            user_repository: Repository for reading/writing User entities.
            refresh_token_repository: Repository for tracking issued refresh tokens.
        """
        self._user_repository = user_repository
        self._refresh_token_repository = refresh_token_repository

    async def execute(self, data: LoginInput) -> AuthTokens:
        """Authenticates a user and issues an access/refresh token pair.

        Args:
            data: Login credentials, plus an MFA code if the account requires one.

        Returns:
            A fresh access/refresh token pair.

        Raises:
            InvalidCredentialsError: If the email/password combination is wrong.
            AccountInactiveError: If the account has been deactivated.
            MfaRequiredError: If the account has MFA enabled and no code was supplied.
            InvalidMfaCodeError: If an MFA code was supplied but is incorrect.
        """
        user = await self._user_repository.get_by_email(Email(data.email))
        if user is None or not verify_password(data.password, user.hashed_password):
            raise InvalidCredentialsError()

        if not user.can_authenticate():
            raise AccountInactiveError()

        if user.mfa_enabled:
            if data.mfa_code is None:
                raise MfaRequiredError()
            assert user.mfa_secret is not None  # invariant: mfa_enabled implies a secret exists
            if not verify_totp_code(user.mfa_secret, data.mfa_code):
                raise InvalidMfaCodeError()

        user.last_login_at = datetime.now(timezone.utc)
        await self._user_repository.update(user)

        access_token = create_access_token(user.id)
        refresh_token, jti, expires_at = create_refresh_token(user.id)
        await self._refresh_token_repository.add(
            RefreshToken(jti=jti, user_id=user.id, expires_at=expires_at)
        )

        return AuthTokens(access_token=access_token, refresh_token=refresh_token)
