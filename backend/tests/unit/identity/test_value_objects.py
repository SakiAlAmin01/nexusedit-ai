"""
Unit tests for src.domain.identity.value_objects.
"""

import pytest

from src.domain.identity.value_objects import Email, Role


def test_email_normalizes_case_and_whitespace():
    email = Email("  Jane.Doe@Example.COM  ")

    assert str(email) == "jane.doe@example.com"


@pytest.mark.parametrize("invalid", ["not-an-email", "missing-at.com", "@missing-local.com", ""])
def test_email_rejects_invalid_values(invalid):
    with pytest.raises(ValueError):
        Email(invalid)


def test_email_equality_is_value_based():
    assert Email("a@example.com") == Email("A@Example.com")


@pytest.mark.parametrize(
    ("role", "required", "expected"),
    [
        (Role.SUPER_ADMIN, Role.ADMIN, True),
        (Role.ADMIN, Role.ADMIN, True),
        (Role.USER, Role.ADMIN, False),
        (Role.ORG_ADMIN, Role.USER, True),
    ],
)
def test_role_satisfies_hierarchy(role, required, expected):
    assert role.satisfies(required) is expected
