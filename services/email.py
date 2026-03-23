"""Email service for sending verification and password-reset messages."""

import os

from dotenv import load_dotenv
from fastapi_mail import ConnectionConfig, FastMail, MessageSchema, MessageType

load_dotenv()

_mail_config = ConnectionConfig(
    MAIL_USERNAME=os.getenv("MAIL_USERNAME", ""),
    MAIL_PASSWORD=os.getenv("MAIL_PASSWORD", ""),
    MAIL_FROM=os.getenv("MAIL_FROM", "noreply@example.com"),
    MAIL_PORT=int(os.getenv("MAIL_PORT", "587")),
    MAIL_SERVER=os.getenv("MAIL_SERVER", "smtp.gmail.com"),
    MAIL_STARTTLS=True,
    MAIL_SSL_TLS=False,
    USE_CREDENTIALS=True,
    VALIDATE_CERTS=True,
)


async def send_verification_email(
    email: str, token: str, base_url: str
) -> None:
    """Send an e-mail verification message to the given address.

    Args:
        email: Recipient e-mail address.
        token: The signed verification JWT to embed in the link.
        base_url: The base URL of the running application (used to build the
            verification link, e.g. ``http://localhost:8000/``).
    """
    verify_url = f"{base_url.rstrip('/')}/auth/verify/{token}"
    message = MessageSchema(
        subject="Verify your email address",
        recipients=[email],
        body=(
            f"Hello!\n\n"
            f"Please verify your email by clicking the link below:\n\n"
            f"{verify_url}\n\n"
            f"The link is valid for 24 hours.\n"
        ),
        subtype=MessageType.plain,
    )
    fm = FastMail(_mail_config)
    await fm.send_message(message)


async def send_password_reset_email(
    email: str, token: str, base_url: str
) -> None:
    """Send a password-reset e-mail to the given address.

    Args:
        email: Recipient e-mail address.
        token: The signed password-reset JWT to embed in the link.
        base_url: The base URL of the running application (used to build the
            reset link, e.g. ``http://localhost:8000/``).
    """
    reset_url = f"{base_url.rstrip('/')}/auth/reset-password/{token}"
    message = MessageSchema(
        subject="Reset your password",
        recipients=[email],
        body=(
            f"Hello!\n\n"
            f"You requested a password reset. Click the link below:\n\n"
            f"{reset_url}\n\n"
            f"The link is valid for 1 hour. If you did not request a reset, "
            f"please ignore this message.\n"
        ),
        subtype=MessageType.plain,
    )
    fm = FastMail(_mail_config)
    await fm.send_message(message)
