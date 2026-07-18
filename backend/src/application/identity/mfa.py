"""
Use cases: TOTP MFA enrollment.

Enrollment is a two-step flow — `EnableMfaUseCase` generates a secret and
provisioning URI without persisting anything as "enabled" yet;
`ConfirmMfaUseCase` only flips `mfa_enabled` on once the user proves they
scanned the QR code correctly, so an interrupted setup never leaves an
account silently requiring a code the user never actually captured.
"""

import uuid

from src.application.identity.dto import MfaSetupOutput
from src.domain.identity.exceptions import InvalidMfaCodeError, MfaAlreadyEnabledError
from src.domain.identity.repositories import UserRepository
from src.exceptions.base import NotFoundError
from src.infrastructure.security.totp_service import (
    build_provisioning_uri,
    generate_totp_secret,
    verify_totp_code,
)


class EnableMfaUseCase:
    """Generates a new TOTP secret for a user and returns its provisioning URI."""

    def __init__(self, user_repository: UserRepository) -> None:
        """Initializes the use case.

        Args:
            user_repository: Repository for reading/writing User entities.
        """
        self._user_repository = user_repository

    async def execute(self, user_id: uuid.UUID) -> MfaSetupOutput:
        """Starts MFA enrollment for a user.

        Args:
            user_id: The user enrolling in MFA.

        Returns:
            The generated secret and its otpauth:// provisioning URI, for
            rendering as a QR code client-side.

        Raises:
            NotFoundError: If the user does not exist.
            MfaAlreadyEnabledError: If MFA is already active on this account.
        """
        user = await self._user_repository.get_by_id(user_id)
        if user is None:
            raise NotFoundError("User not found.")
        if user.mfa_enabled:
            raise MfaAlreadyEnabledError()

        secret = generate_totp_secret()
        user.mfa_secret = secret
        await self._user_repository.update(user)

        return MfaSetupOutput(
            secret=secret,
            provisioning_uri=build_provisioning_uri(secret, str(user.email)),
        )


class ConfirmMfaUseCase:
    """Confirms MFA enrollment by validating a code against the pending secret."""

    def __init__(self, user_repository: UserRepository) -> None:
        """Initializes the use case.

        Args:
            user_repository: Repository for reading/writing User entities.
        """
        self._user_repository = user_repository

    async def execute(self, user_id: uuid.UUID, code: str) -> None:
        """Confirms MFA enrollment, activating it on the account.

        Args:
            user_id: The user confirming MFA enrollment.
            code: The 6-digit code generated from the enrolled secret.

        Raises:
            NotFoundError: If the user does not exist.
            InvalidMfaCodeError: If no enrollment is pending, or the code is wrong.
        """
        user = await self._user_repository.get_by_id(user_id)
        if user is None:
            raise NotFoundError("User not found.")
        if user.mfa_secret is None or not verify_totp_code(user.mfa_secret, code):
            raise InvalidMfaCodeError()

        user.mfa_enabled = True
        await self._user_repository.update(user)
