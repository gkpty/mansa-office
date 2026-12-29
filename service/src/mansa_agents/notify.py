"""Email for reminders. Optional: without SMTP_HOST, reminders stay in the office app."""

from __future__ import annotations

import asyncio
import logging
import smtplib
from email.message import EmailMessage

from .settings import Settings

logger = logging.getLogger(__name__)


def email_ready(settings: Settings, to: str | None = None) -> bool:
    return bool(settings.smtp_host and (to or settings.reminder_to))


def _send(settings: Settings, subject: str, body: str, to: str) -> None:
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.reminder_from or settings.smtp_user
    msg["To"] = to
    msg.set_content(body)
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=30) as smtp:
        smtp.starttls()
        if settings.smtp_user:
            smtp.login(settings.smtp_user, settings.smtp_password.get_secret_value())
        smtp.send_message(msg)


async def send_email(settings: Settings, subject: str, body: str, *, to: str | None = None) -> bool:
    """True when sent. A failure is logged, never raised: the reminder is in the app anyway.
    Goes to ``to`` when given, else to REMINDER_TO."""
    if not email_ready(settings, to):
        return False
    try:
        await asyncio.to_thread(_send, settings, subject, body, to or settings.reminder_to)
        return True
    except (OSError, smtplib.SMTPException):
        logger.exception("reminder email failed: %s", subject)
        return False
