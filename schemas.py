from datetime import date
from typing import Optional

from pydantic import BaseModel, EmailStr

from models import UserRole


# ── Contact schemas ──────────────────────────────────────────────────────────

class ContactBase(BaseModel):
    """Shared fields for contact request/response schemas."""

    first_name: str
    last_name: str
    email: EmailStr
    phone: str
    birthday: date
    additional_info: Optional[str] = None


class ContactCreate(ContactBase):
    """Schema for creating a new contact."""


class ContactUpdate(BaseModel):
    """Schema for partially updating an existing contact."""

    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    birthday: Optional[date] = None
    additional_info: Optional[str] = None


class ContactResponse(ContactBase):
    """Schema returned when reading a contact."""

    id: int

    model_config = {"from_attributes": True}


# ── User schemas ─────────────────────────────────────────────────────────────

class UserCreate(BaseModel):
    """Schema for user registration."""

    email: EmailStr
    password: str


class UserLogin(BaseModel):
    """Schema for user login."""

    email: EmailStr
    password: str


class UserResponse(BaseModel):
    """Schema returned when reading a user profile."""

    id: int
    email: EmailStr
    is_verified: bool
    avatar_url: Optional[str] = None
    role: UserRole

    model_config = {"from_attributes": True}


# ── Token schemas ────────────────────────────────────────────────────────────

class TokenResponse(BaseModel):
    """Schema for JWT token response."""

    access_token: str
    token_type: str = "bearer"


# ── Password reset schemas ───────────────────────────────────────────────────

class PasswordResetRequest(BaseModel):
    """Schema for initiating a password reset."""

    email: EmailStr


class PasswordResetConfirm(BaseModel):
    """Schema for confirming a password reset with a new password."""

    token: str
    new_password: str
