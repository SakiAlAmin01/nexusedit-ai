"""
TOTP (Time-based One-Time Password) service for multi-factor authentication.

Compatible with any standard authenticator app (Google Authenticator, Authy,
1Password, etc.) via the standard `otpauth://` provisioning URI.
"""

import pyotp

from src.config.settings import get_settings


def generate_totp_secret() -> str:
    """Generates a new random base32 TOTP secret.

    Returns:
        A base32-encoded secret string, to be stored on the user's account
        only after they confirm setup with a valid code (see
        `verify_totp_code`) — never enable MFA on an unconfirmed secret.
    """
    return pyotp.random_base32()


def build_provisioning_uri(secret: str, account_email: str) -> str:
    """Builds the otpauth:// URI used to render a QR code for authenticator apps.

    Args:
        secret: The account's base32 TOTP secret.
        account_email: The user's email, shown in the authenticator app as
            the account label.

    Returns:
        A standard otpauth:// provisioning URI string.
    """
    settings = get_settings()
    issuer = settings.app_name.replace(" - Core API", "")
    return pyotp.totp.TOTP(secret).provisioning_uri(name=account_email, issuer_name=issuer)


def verify_totp_code(secret: str, code: str) -> bool:
    """Verifies a 6-digit TOTP code against the account's secret.

    Allows one time-step of clock drift in either direction, matching
    common authenticator app behavior.

    Args:
        secret: The account's base32 TOTP secret.
        code: The 6-digit code the user entered.

    Returns:
        True if the code is valid for the current (or adjacent) time window.
    """
    return pyotp.totp.TOTP(secret).verify(code, valid_window=1)
