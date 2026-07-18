"""
Unit tests for src.infrastructure.security.password_hasher.
"""

from src.infrastructure.security.password_hasher import (
    hash_password,
    needs_rehash,
    verify_password,
)


def test_hash_password_produces_a_verifiable_hash():
    hashed = hash_password("correct-horse-battery-staple")

    assert hashed != "correct-horse-battery-staple"
    assert verify_password("correct-horse-battery-staple", hashed)


def test_verify_password_rejects_wrong_password():
    hashed = hash_password("correct-horse-battery-staple")

    assert not verify_password("wrong-password", hashed)


def test_hash_password_produces_different_hashes_for_same_input():
    """Bcrypt salts each hash, so two hashes of the same password must differ."""
    first = hash_password("same-password-123")
    second = hash_password("same-password-123")

    assert first != second
    assert verify_password("same-password-123", first)
    assert verify_password("same-password-123", second)


def test_needs_rehash_is_false_for_freshly_hashed_password():
    hashed = hash_password("correct-horse-battery-staple")

    assert needs_rehash(hashed) is False
