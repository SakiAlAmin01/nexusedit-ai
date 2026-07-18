"""
Identity domain exceptions.

Subclasses of the shared `NexusEditError` hierarchy (see
`src/exceptions/base.py`), scoped to authentication and account failures.
"""

from src.exceptions.base import ConflictError, ForbiddenError, UnauthorizedError


class EmailAlreadyRegisteredError(ConflictError):
    """Raised when registration is attempted with an email already in use."""

    code = "EMAIL_ALREADY_REGISTERED"

    def __init__(self) -> None:
        super().__init__("An account with this email already exists.")


class InvalidCredentialsError(UnauthorizedError):
    """Raised when login credentials do not match any active account.

    Deliberately identical whether the email doesn't exist or the password
    is wrong, to avoid leaking which emails are registered.
    """

    code = "INVALID_CREDENTIALS"

    def __init__(self) -> None:
        super().__init__("Incorrect email or password.")


class AccountInactiveError(ForbiddenError):
    """Raised when authentication is attempted against a deactivated account."""

    code = "ACCOUNT_INACTIVE"

    def __init__(self) -> None:
        super().__init__("This account has been deactivated.")


class InvalidRefreshTokenError(UnauthorizedError):
    """Raised when a refresh token is malformed, expired, or revoked."""

    code = "INVALID_REFRESH_TOKEN"

    def __init__(self) -> None:
        super().__init__("This session has expired. Please log in again.")


class MfaRequiredError(UnauthorizedError):
    """Raised when login succeeds on password but the account requires an MFA code."""

    code = "MFA_REQUIRED"

    def __init__(self) -> None:
        super().__init__("Multi-factor authentication code required.")


class InvalidMfaCodeError(UnauthorizedError):
    """Raised when a provided TOTP code does not validate."""

    code = "INVALID_MFA_CODE"

    def __init__(self) -> None:
        super().__init__("The verification code is incorrect or has expired.")


class MfaAlreadyEnabledError(ConflictError):
    """Raised when MFA setup is attempted on an account that already has it enabled."""

    code = "MFA_ALREADY_ENABLED"

    def __init__(self) -> None:
        super().__init__("Multi-factor authentication is already enabled on this account.")
