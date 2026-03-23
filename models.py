import enum

from sqlalchemy import (
    Boolean, Column, Date, Enum, ForeignKey, Integer, String, Text
)
from sqlalchemy.orm import relationship

from database import Base


class UserRole(str, enum.Enum):
    """Enumeration of available user roles."""

    user = "user"
    admin = "admin"


class User(Base):
    """ORM model for the ``users`` table.

    Attributes:
        id: Primary key.
        email: Unique user e-mail address.
        hashed_password: Bcrypt-hashed password.
        is_verified: Whether the e-mail has been confirmed.
        avatar_url: Optional URL of the profile picture stored on Cloudinary.
        role: Access role – ``user`` (default) or ``admin``.
        contacts: One-to-many relationship to :class:`Contact`.
    """

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(100), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    avatar_url = Column(String(500), nullable=True)
    role = Column(Enum(UserRole), default=UserRole.user, nullable=False)

    contacts = relationship("Contact", back_populates="owner")


class Contact(Base):
    """ORM model for the ``contacts`` table.

    Attributes:
        id: Primary key.
        first_name: Contact's first name.
        last_name: Contact's last name.
        email: Unique e-mail address of the contact.
        phone: Phone number.
        birthday: Date of birth.
        additional_info: Optional free-text notes.
        user_id: Foreign key referencing the owning :class:`User`.
        owner: Many-to-one relationship back to :class:`User`.
    """

    __tablename__ = "contacts"

    id = Column(Integer, primary_key=True, index=True)
    first_name = Column(String(50), nullable=False)
    last_name = Column(String(50), nullable=False)
    email = Column(String(100), unique=True, nullable=False, index=True)
    phone = Column(String(20), nullable=False)
    birthday = Column(Date, nullable=False)
    additional_info = Column(Text, nullable=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    owner = relationship("User", back_populates="contacts")
