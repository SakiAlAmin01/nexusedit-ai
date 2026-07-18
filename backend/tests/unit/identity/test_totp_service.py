"""
Unit tests for src.infrastructure.security.totp_service.
"""

import pyotp

from src.infrastructure.security.totp_service import (
    build_provisioning_uri,
    generate_totp_secret,
    verify_totp_code,
)


def test_generate_totp_secret_produces_valid_base32():
    secret = generate_totp_secret()

    assert len(secret) == 32
    assert secret == secret.upper()


def test_verify_totp_code_accepts_current_code():
    secret = generate_totp_secret()
    current_code = pyotp.TOTP(secret).now()

    assert verify_totp_code(secret, current_code) is True


def test_verify_totp_code_rejects_wrong_code():
    secret = generate_totp_secret()

    assert verify_totp_code(secret, "000000") is False


def test_provisioning_uri_contains_issuer_and_account():
    secret = generate_totp_secret()

    uri = build_provisioning_uri(secret, "jane@example.com")

    assert uri.startswith("otpauth://totp/")
    assert "jane%40example.com" in uri
    assert "issuer=" in uri
