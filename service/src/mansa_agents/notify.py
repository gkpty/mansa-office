"""Email for reminders. Optional: without SMTP_HOST, reminders stay in the office app."""

from __future__ import annotations

import asyncio
import logging
import smtplib
from email.message import EmailMessage

from .settings import Settings

logger = logging.getLogger(__name__)


def email_ready(settings: Settings) -> bool:
    return bool(settings.smtp_host and settings.reminder_to)


def _send(settings: Settings, subject: str, body: str) -> None:
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.reminder_from or settings.smtp_user
    msg["To"] = settings.reminder_to
    msg.set_content(body)
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=30) as smtp:
        smtp.starttls()
        if settings.smtp_user:
            smtp.login(settings.smtp_user, settings.smtp_password.get_secret_value())
        smtp.send_message(msg)


async def send_email(settings: Settings, subject: str, body: str) -> bool:
    """True when sent. A failure is logged, never raised: the reminder is in the app anyway."""
    if not email_ready(settings):
        return False
    try:
        await asyncio.to_thread(_send, settings, subject, body)
        return True
    except (OSError, smtplib.SMTPException):
        logger.exception("reminder email failed: %s", subject)
        return False
