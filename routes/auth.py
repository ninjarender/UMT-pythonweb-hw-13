"""
Authentication routes: register, login, email verification, password reset.
"""

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Request,
    status,
)
from sqlalchemy.orm import Session

from database import get_db
from models import User
from schemas import (
    PasswordResetConfirm,
    PasswordResetRequest,
    TokenResponse,
    UserCreate,
    UserLogin,
    UserResponse,
)
from services.auth import (
    create_access_token,
    create_email_token,
    create_password_reset_token,
    decode_password_reset_token,
    decode_token,
    hash_password,
    verify_password,
)
from services.email import send_password_reset_email, send_verification_email

router = APIRouter(prefix="/auth", tags=["auth"])

_409_CONFLICT = {
    409: {
        "description": "User with this email already exists",
        "content": {
            "application/json": {
                "example": {"detail": "User with this email already exists"}
            }
        },
    }
}

_401_UNAUTHORIZED = {
    401: {
        "description": "Invalid credentials",
        "content": {
            "application/json": {
                "example": {"detail": "Invalid email or password"}
            }
        },
    }
}


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    responses={**_409_CONFLICT},
)
async def register(
    body: UserCreate,
    background_tasks: BackgroundTasks,
    request: Request,
    db: Session = Depends(get_db),
):
    """Register a new user and send a verification email.

    Args:
        body: Registration payload containing ``email`` and ``password``.
        background_tasks: FastAPI background-task runner for sending email.
        request: Incoming HTTP request (used to derive ``base_url``).
        db: Database session injected by FastAPI.

    Raises:
        :exc:`fastapi.HTTPException` 409: If a user with that e-mail
            already exists.

    Returns:
        The newly created :class:`~schemas.UserResponse`.
    """
    existing = db.query(User).filter(User.email == body.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User with this email already exists",
        )

    user = User(
        email=body.email,
        hashed_password=hash_password(body.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_email_token({"sub": user.email})
    base_url = str(request.base_url)
    background_tasks.add_task(
        send_verification_email, user.email, token, base_url
    )

    return user


@router.post(
    "/login",
    response_model=TokenResponse,
    responses={**_401_UNAUTHORIZED},
)
def login(body: UserLogin, db: Session = Depends(get_db)):
    """Authenticate a user and return a JWT access token.

    Args:
        body: Login payload containing ``email`` and ``password``.
        db: Database session injected by FastAPI.

    Raises:
        :exc:`fastapi.HTTPException` 401: If credentials are invalid.

    Returns:
        A :class:`~schemas.TokenResponse` with the access token.
    """
    user = db.query(User).filter(User.email == body.email).first()
    if not user or not verify_password(body.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    access_token = create_access_token({"sub": user.email})
    return {"access_token": access_token, "token_type": "bearer"}


@router.get("/verify/{token}")
def verify_email(token: str, db: Session = Depends(get_db)):
    """Verify a user's email address using the token sent by email.

    Args:
        token: The signed JWT from the verification link.
        db: Database session injected by FastAPI.

    Raises:
        :exc:`fastapi.HTTPException` 400: If the token is invalid or expired.
        :exc:`fastapi.HTTPException` 404: If the user is not found.

    Returns:
        A JSON message confirming successful verification.
    """
    email = decode_token(token)
    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification token",
        )

    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    if user.is_verified:
        return {"message": "Email is already verified"}

    user.is_verified = True
    db.commit()
    return {"message": "Email verified successfully"}


@router.post("/request-password-reset", status_code=status.HTTP_200_OK)
async def request_password_reset(
    body: PasswordResetRequest,
    background_tasks: BackgroundTasks,
    request: Request,
    db: Session = Depends(get_db),
):
    """Request a password-reset link to be sent by email.

    Always returns 200 OK regardless of whether the address exists, to avoid
    leaking information about registered accounts.

    Args:
        body: Payload containing the ``email`` address.
        background_tasks: FastAPI background-task runner for sending email.
        request: Incoming HTTP request (used to derive ``base_url``).
        db: Database session injected by FastAPI.

    Returns:
        A JSON message advising the user to check their inbox.
    """
    user = db.query(User).filter(User.email == body.email).first()
    if user:
        token = create_password_reset_token(user.email)
        base_url = str(request.base_url)
        background_tasks.add_task(
            send_password_reset_email, user.email, token, base_url
        )
    return {
        "message": "If that email is registered, a reset link has been sent."
    }


@router.post("/reset-password", status_code=status.HTTP_200_OK)
def reset_password(
    body: PasswordResetConfirm,
    db: Session = Depends(get_db),
):
    """Confirm a password reset using the token from the reset email.

    Args:
        body: Payload containing the ``token`` and ``new_password``.
        db: Database session injected by FastAPI.

    Raises:
        :exc:`fastapi.HTTPException` 400: If the token is invalid, expired, or
            the user does not exist.

    Returns:
        A JSON message confirming the password has been updated.
    """
    email = decode_password_reset_token(body.token)
    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset token",
        )

    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset token",
        )

    user.hashed_password = hash_password(body.new_password)
    db.commit()
    return {"message": "Password has been reset successfully"}
