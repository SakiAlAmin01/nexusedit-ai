"""
Identity application-layer DTOs.

Plain data carriers passed between the API layer and use cases — kept
separate from both the API's Pydantic schemas (which also handle wire-format
validation) and the domain entities (which carry behavior).
"""

import uuid
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RegisterUserInput:
    email: str
    password: str
    full_name: str


@dataclass(frozen=True, slots=True)
class LoginInput:
    email: str
    password: str
    mfa_code: str | None = None


@dataclass(frozen=True, slots=True)
class AuthTokens:
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


@dataclass(frozen=True, slots=True)
class MfaSetupOutput:
    secret: str
    provisioning_uri: str


@dataclass(frozen=True, slots=True)
class UserOutput:
    id: uuid.UUID
    email: str
    full_name: str
    role: str
    is_email_verified: bool
    mfa_enabled: bool
