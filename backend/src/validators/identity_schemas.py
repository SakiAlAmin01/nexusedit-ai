"""
Pydantic schemas for the Identity & Access API.

Per the Validators layer's responsibility, wire-format validation (types,
lengths, patterns) lives here, separate from domain rules (e.g., email
normalization) in `src/domain/identity/value_objects.py`.
"""

import uuid

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    """Request body for POST /auth/register."""

    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    full_name: str = Field(min_length=1, max_length=255)


class LoginRequest(BaseModel):
    """Request body for POST /auth/login."""

    email: EmailStr
    password: str
    mfa_code: str | None = Field(default=None, min_length=6, max_length=6)


class RefreshRequest(BaseModel):
    """Request body for POST /auth/refresh and POST /auth/logout."""

    refresh_token: str


class MfaConfirmRequest(BaseModel):
    """Request body for POST /auth/mfa/confirm."""

    code: str = Field(min_length=6, max_length=6)


class TokenResponse(BaseModel):
    """Response body for successful login/refresh."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    """Public-facing representation of a user account."""

    id: uuid.UUID
    email: str
    full_name: str
    role: str
    is_email_verified: bool
    mfa_enabled: bool


class MfaSetupResponse(BaseModel):
    """Response body for POST /auth/mfa/enable."""

    secret: str
    provisioning_uri: str
