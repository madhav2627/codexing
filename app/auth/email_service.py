import logging
import smtplib
from email.message import EmailMessage

from flask import current_app

logger = logging.getLogger(__name__)


def send_email(to_email: str, subject: str, body_text: str) -> bool:
    server = current_app.config.get("MAIL_SERVER")
    if not server:
        logger.info("[DEV EMAIL] To=%s | Subject=%s | Body=%s", to_email, subject, body_text)
        return False

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = current_app.config.get("MAIL_FROM", "noreply@codexing.local")
    msg["To"] = to_email
    msg.set_content(body_text)

    port = int(current_app.config.get("MAIL_PORT", 587))
    use_tls = bool(current_app.config.get("MAIL_USE_TLS", True))
    username = current_app.config.get("MAIL_USERNAME", "")
    password = current_app.config.get("MAIL_PASSWORD", "")

    try:
        with smtplib.SMTP(server, port, timeout=10) as smtp:
            if use_tls:
                smtp.starttls()
            if username and password:
                smtp.login(username, password)
            smtp.send_message(msg)
        return True
    except Exception as exc:
        logger.exception("Failed sending email to %s: %s", to_email, exc)
        return False


def send_verification_email(user, raw_token: str) -> str:
    base_url = current_app.config.get("APP_BASE_URL", "http://127.0.0.1:5000")
    verify_url = f"{base_url}/verify-email?token={raw_token}"
    subject = "Verify your Codexing account"
    body = (
        f"Hi {user.full_name},\n\n"
        f"Welcome to Codexing! Verify your email address using the link below:\n"
        f"{verify_url}\n\n"
        f"This link expires in 24 hours.\n"
    )
    send_email(user.email, subject, body)
    return verify_url


def send_password_reset_email(user, raw_token: str) -> str:
    base_url = current_app.config.get("APP_BASE_URL", "http://127.0.0.1:5000")
    reset_url = f"{base_url}/reset-password?token={raw_token}"
    subject = "Reset your Codexing password"
    body = (
        f"Hi {user.full_name},\n\n"
        f"Reset your Codexing password using the link below:\n"
        f"{reset_url}\n\n"
        f"If you did not request this, you can safely ignore this message.\n"
    )
    send_email(user.email, subject, body)
    return reset_url
