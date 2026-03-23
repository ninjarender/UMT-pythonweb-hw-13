"""User profile routes: get current user, update avatar (admin only)."""

import os

import cloudinary
import cloudinary.uploader
from dotenv import load_dotenv
from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Request,
    UploadFile,
    status,
)
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.orm import Session

from database import get_db
from models import User, UserRole
from schemas import UserResponse
from services.auth import get_current_user

load_dotenv()

cloudinary.config(
    cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
    api_key=os.getenv("CLOUDINARY_API_KEY"),
    api_secret=os.getenv("CLOUDINARY_API_SECRET"),
)

limiter = Limiter(key_func=get_remote_address)
router = APIRouter(prefix="/users", tags=["users"])

_401_UNAUTHORIZED = {
    401: {
        "description": "Not authenticated",
        "content": {
            "application/json": {
                "example": {"detail": "Could not validate credentials"}
            }
        },
    }
}

_403_FORBIDDEN = {
    403: {
        "description": "Insufficient permissions",
        "content": {
            "application/json": {
                "example": {"detail": "Admin role required"}
            }
        },
    }
}


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """FastAPI dependency that enforces the ``admin`` role.

    Args:
        current_user: The authenticated user resolved by
            :func:`~services.auth.get_current_user`.

    Raises:
        :exc:`fastapi.HTTPException` 403: If the user does not have the
            ``admin`` role.

    Returns:
        The authenticated :class:`~models.User` when the role check passes.
    """
    if current_user.role != UserRole.admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin role required",
        )
    return current_user


@router.get(
    "/me", response_model=UserResponse, responses={**_401_UNAUTHORIZED}
)
@limiter.limit("10/minute")
def get_me(
    request: Request,
    current_user: User = Depends(get_current_user),
):
    """Return the currently authenticated user's profile (rate-limited to
    10/min).

    Args:
        request: Incoming HTTP request (required by SlowAPI rate limiter).
        current_user: The authenticated :class:`~models.User`.

    Returns:
        The current user's :class:`~schemas.UserResponse`.
    """
    return current_user


@router.patch(
    "/me/avatar",
    response_model=UserResponse,
    responses={**_401_UNAUTHORIZED, **_403_FORBIDDEN},
)
async def update_avatar(
    file: UploadFile = File(...),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Upload a new avatar to Cloudinary and update the user's profile.

    Only users with the ``admin`` role may call this endpoint.

    Args:
        file: The image file to upload.
        current_user: The authenticated admin :class:`~models.User`
            (injected via :func:`require_admin` which enforces the
            ``admin`` role).
        db: Database session injected by FastAPI.

    Returns:
        The updated :class:`~schemas.UserResponse` containing the new
        ``avatar_url``.
    """
    result = cloudinary.uploader.upload(
        file.file,
        public_id=f"contacts_app/avatars/user_{current_user.id}",
        overwrite=True,
        folder="",
    )
    current_user.avatar_url = result["secure_url"]
    db.add(current_user)
    db.commit()
    db.refresh(current_user)
    return current_user
