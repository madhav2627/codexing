import logging
import smtplib
from email.message import EmailMessage

import requests
from flask import current_app, has_request_context, request

logger = logging.getLogger(__name__)


def is_email_configured() -> bool:
    return bool(
        (current_app.config.get("RESEND_API_KEY") or "").strip()
        or (current_app.config.get("BREVO_API_KEY") or "").strip()
        or (current_app.config.get("MAIL_SERVER") or "").strip()
    )


def get_app_base_url() -> str:
    configured = (current_app.config.get("APP_BASE_URL") or "").strip().rstrip("/")
    if configured:
        return configured
    if has_request_context() and request.host_url:
        return request.host_url.rstrip("/")
    return "http://127.0.0.1:5000"


def _send_via_resend(api_key: str, from_email: str, to_email: str, subject: str, body_text: str) -> bool:
    try:
        resp = requests.post(
            "https://api.resend.com/emails",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "from": from_email,
                "to": [to_email],
                "subject": subject,
                "text": body_text,
            },
            timeout=10,
        )
        if resp.status_code >= 400:
            logger.warning("Resend API failed (%s): %s", resp.status_code, resp.text[:300])
            return False
        return True
    except requests.RequestException as exc:
        logger.exception("Resend request error: %s", exc)
        return False


def _send_via_brevo(api_key: str, from_email: str, to_email: str, subject: str, body_text: str) -> bool:
    try:
        resp = requests.post(
            "https://api.brevo.com/v3/smtp/email",
            headers={
                "api-key": api_key,
                "Content-Type": "application/json",
            },
            json={
                "sender": {"email": from_email, "name": "Codexing"},
                "to": [{"email": to_email}],
                "subject": subject,
                "textContent": body_text,
            },
            timeout=10,
        )
        if resp.status_code >= 400:
            logger.warning("Brevo API failed (%s): %s", resp.status_code, resp.text[:300])
            return False
        return True
    except requests.RequestException as exc:
        logger.exception("Brevo request error: %s", exc)
        return False


def send_email(to_email: str, subject: str, body_text: str) -> bool:
    from_email = current_app.config.get("MAIL_FROM", "noreply@codexing.local")

    resend_key = (current_app.config.get("RESEND_API_KEY") or "").strip()
    if resend_key:
        return _send_via_resend(resend_key, from_email, to_email, subject, body_text)

    brevo_key = (current_app.config.get("BREVO_API_KEY") or "").strip()
    if brevo_key:
        return _send_via_brevo(brevo_key, from_email, to_email, subject, body_text)

    server = (current_app.config.get("MAIL_SERVER") or "").strip()
    if not server:
        logger.info("[DEV EMAIL] To=%s | Subject=%s | Body=%s", to_email, subject, body_text)
        return False

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = from_email
    msg["To"] = to_email
    msg.set_content(body_text)

    port = int(current_app.config.get("MAIL_PORT", 587))
    use_tls = bool(current_app.config.get("MAIL_USE_TLS", True))
    use_ssl = bool(current_app.config.get("MAIL_USE_SSL", False))
    username = current_app.config.get("MAIL_USERNAME", "")
    password = current_app.config.get("MAIL_PASSWORD", "")

    try:
        smtp_cls = smtplib.SMTP_SSL if use_ssl else smtplib.SMTP
        with smtp_cls(server, port, timeout=10) as smtp:
            if use_tls and not use_ssl:
                smtp.starttls()
            if username and password:
                smtp.login(username, password)
            smtp.send_message(msg)
        return True
    except Exception as exc:
        logger.exception("Failed sending email to %s: %s", to_email, exc)
        return False


def send_verification_email(user, raw_token: str) -> str:
    verify_url = f"{get_app_base_url()}/verify-email?token={raw_token}"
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
    reset_url = f"{get_app_base_url()}/reset-password?token={raw_token}"
    subject = "Reset your Codexing password"
    body = (
        f"Hi {user.full_name},\n\n"
        f"Reset your Codexing password using the link below:\n"
        f"{reset_url}\n\n"
        f"This link expires in 60 minutes. If you did not request this, you can safely ignore this message.\n"
    )
    send_email(user.email, subject, body)
    return reset_url
