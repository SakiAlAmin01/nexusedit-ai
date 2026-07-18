"""
Identity domain value objects.

Per Clean Architecture, these types encode domain rules (what makes an email
"valid" for our purposes, what a role hierarchy means) independently of
FastAPI, Pydantic, or SQLAlchemy. Application and infrastructure code depend
on these; these depend on nothing.
"""

import re
from dataclasses import dataclass
from enum import Enum

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@dataclass(frozen=True, slots=True)
class Email:
    """A validated email address.

    Attributes:
        value: The normalized (lowercased, trimmed) email address.
    """

    value: str

    def __post_init__(self) -> None:
        """Validates and normalizes the email at construction time.

        Raises:
            ValueError: If the value is not a plausible email address.
        """
        normalized = self.value.strip().lower()
        if not _EMAIL_PATTERN.match(normalized):
            raise ValueError(f"'{self.value}' is not a valid email address.")
        object.__setattr__(self, "value", normalized)

    def __str__(self) -> str:
        return self.value


class Role(str, Enum):
    """Role hierarchy for role-based access control.

    Ordered from least to most privileged. Numeric rank (via `rank`) lets
    permission checks express "at least this privileged" rather than
    enumerating every valid role at each call site.
    """

    USER = "user"
    ORG_ADMIN = "org_admin"
    ADMIN = "admin"
    SUPER_ADMIN = "super_admin"

    @property
    def rank(self) -> int:
        """Returns this role's position in the privilege hierarchy (higher = more privileged)."""
        return {
            Role.USER: 0,
            Role.ORG_ADMIN: 1,
            Role.ADMIN: 2,
            Role.SUPER_ADMIN: 3,
        }[self]

    def satisfies(self, required: "Role") -> bool:
        """Checks whether this role meets or exceeds a required role's privilege level.

        Args:
            required: The minimum role required for some action.

        Returns:
            True if this role's rank is >= the required role's rank.
        """
        return self.rank >= required.rank
