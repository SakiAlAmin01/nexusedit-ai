"""
Password hashing service.

Isolated behind this module so the hashing algorithm (bcrypt today) can be
upgraded later (e.g., to Argon2) by changing one file, with `needs_rehash`
supporting a transparent migration path for existing users.
"""

from passlib.context import CryptContext

_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(plain_password: str) -> str:
    """Hashes a plaintext password for storage.

    Args:
        plain_password: The user's plaintext password. Never logged or persisted.

    Returns:
        A bcrypt hash string, safe to store in the database.
    """
    return _pwd_context.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies a plaintext password against a stored hash.

    Args:
        plain_password: The password supplied at login.
        hashed_password: The stored hash to check against.

    Returns:
        True if the password matches, False otherwise.
    """
    return _pwd_context.verify(plain_password, hashed_password)


def needs_rehash(hashed_password: str) -> bool:
    """Checks whether a stored hash should be regenerated with current parameters.

    Call this after a successful `verify_password` and, if True, re-hash the
    just-verified plaintext password and persist the new hash — the standard
    way to roll forward bcrypt work-factor increases without forcing a
    password reset.

    Args:
        hashed_password: The currently stored hash.

    Returns:
        True if the hash was created with outdated parameters.
    """
    return _pwd_context.needs_update(hashed_password)
