"""
Auth API router.

Every endpoint here is a thin adapter: parse request -> build a use case
with injected repositories -> call it -> map the result to a response
schema. All actual logic lives in `src/application/identity/`.
"""

from fastapi import APIRouter, Depends, status

from src.application.identity.dto import LoginInput, RegisterUserInput
from src.application.identity.login_user import LoginUseCase
from src.application.identity.logout_user import LogoutUseCase
from src.application.identity.mfa import ConfirmMfaUseCase, EnableMfaUseCase
from src.application.identity.refresh_token import RefreshTokenUseCase
from src.application.identity.register_user import RegisterUserUseCase
from src.api.v1.auth.dependencies import (
    get_current_user,
    get_refresh_token_repository,
    get_user_repository,
)
from src.domain.identity.entities import User
from src.infrastructure.db.repositories.refresh_token_repository import (
    SqlAlchemyRefreshTokenRepository,
)
from src.infrastructure.db.repositories.user_repository import SqlAlchemyUserRepository
from src.utilities.response_envelope import success_envelope
from src.validators.identity_schemas import (
    LoginRequest,
    MfaConfirmRequest,
    MfaSetupResponse,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new account",
    responses={409: {"description": "An account with this email already exists."}},
)
async def register(
    body: RegisterRequest,
    user_repository: SqlAlchemyUserRepository = Depends(get_user_repository),
) -> dict:
    """Creates a new user account.

    Password is bcrypt-hashed before storage; the plaintext value never
    reaches the database or logs. Returns 409 if the email is already
    registered — see `EmailAlreadyRegisteredError`.
    """
    use_case = RegisterUserUseCase(user_repository)
    result = await use_case.execute(
        RegisterUserInput(email=body.email, password=body.password, full_name=body.full_name)
    )
    return success_envelope(UserResponse(**result.__dict__).model_dump())


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate and receive an access/refresh token pair",
    responses={
        401: {"description": "Invalid credentials, or invalid/missing MFA code."},
        403: {"description": "Account has been deactivated."},
    },
)
async def login(
    body: LoginRequest,
    user_repository: SqlAlchemyUserRepository = Depends(get_user_repository),
    refresh_token_repository: SqlAlchemyRefreshTokenRepository = Depends(
        get_refresh_token_repository
    ),
) -> dict:
    """Authenticates a user and issues tokens.

    If the account has MFA enabled and no `mfa_code` was supplied, responds
    401 with error code `MFA_REQUIRED` so the client can prompt for a code
    and resubmit — this is the standard two-step login UX for MFA accounts.
    """
    use_case = LoginUseCase(user_repository, refresh_token_repository)
    tokens = await use_case.execute(
        LoginInput(email=body.email, password=body.password, mfa_code=body.mfa_code)
    )
    return success_envelope(TokenResponse(**tokens.__dict__).model_dump())


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Exchange a refresh token for a new token pair",
    responses={401: {"description": "Refresh token is invalid, expired, or already used."}},
)
async def refresh(
    body: RefreshRequest,
    user_repository: SqlAlchemyUserRepository = Depends(get_user_repository),
    refresh_token_repository: SqlAlchemyRefreshTokenRepository = Depends(
        get_refresh_token_repository
    ),
) -> dict:
    """Rotates a refresh token: the presented token is revoked and a new pair is issued."""
    use_case = RefreshTokenUseCase(user_repository, refresh_token_repository)
    tokens = await use_case.execute(body.refresh_token)
    return success_envelope(TokenResponse(**tokens.__dict__).model_dump())


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revoke the current session's refresh token",
)
async def logout(
    body: RefreshRequest,
    refresh_token_repository: SqlAlchemyRefreshTokenRepository = Depends(
        get_refresh_token_repository
    ),
) -> None:
    """Revokes the given refresh token. The paired access token remains valid
    until its own (short) expiry, per stateless-access-token design."""
    use_case = LogoutUseCase(refresh_token_repository)
    await use_case.execute(body.refresh_token)


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get the authenticated user's profile",
)
async def get_me(current_user: User = Depends(get_current_user)) -> dict:
    """Returns the profile of the user identified by the request's access token."""
    return success_envelope(
        UserResponse(
            id=current_user.id,
            email=str(current_user.email),
            full_name=current_user.full_name,
            role=current_user.role.value,
            is_email_verified=current_user.is_email_verified,
            mfa_enabled=current_user.mfa_enabled,
        ).model_dump()
    )


@router.post(
    "/mfa/enable",
    response_model=MfaSetupResponse,
    summary="Begin MFA enrollment",
    responses={409: {"description": "MFA is already enabled on this account."}},
)
async def enable_mfa(
    current_user: User = Depends(get_current_user),
    user_repository: SqlAlchemyUserRepository = Depends(get_user_repository),
) -> dict:
    """Generates a new TOTP secret and provisioning URI for QR-code enrollment.

    MFA is not yet active after this call — the account only requires a code
    at login once `/auth/mfa/confirm` succeeds.
    """
    use_case = EnableMfaUseCase(user_repository)
    result = await use_case.execute(current_user.id)
    return success_envelope(MfaSetupResponse(**result.__dict__).model_dump())


@router.post(
    "/mfa/confirm",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Confirm MFA enrollment",
    responses={401: {"description": "The verification code is incorrect or has expired."}},
)
async def confirm_mfa(
    body: MfaConfirmRequest,
    current_user: User = Depends(get_current_user),
    user_repository: SqlAlchemyUserRepository = Depends(get_user_repository),
) -> None:
    """Validates the enrollment code and activates MFA on the account."""
    use_case = ConfirmMfaUseCase(user_repository)
    await use_case.execute(current_user.id, body.code)
