from flask import Blueprint, current_app, g, jsonify, request

from app.auth.email_service import is_email_configured, send_password_reset_email, send_verification_email
from app.auth.security import (
    attach_session_cookie,
    clear_session_cookie,
    consume_auth_token,
    create_auth_token,
    create_user_session,
    get_or_create_csrf_token,
    hash_password,
    is_valid_email,
    login_required,
    normalize_email,
    revoke_all_user_sessions,
    revoke_current_session,
    validate_password_strength,
    verify_password,
)
from app.extensions import db, limiter
from app.models.language import Language, UserLanguage
from app.models.user import Invitation, PlatformSetting, Role, User, utcnow
from app.services.notification_service import create_notification

auth_api = Blueprint("auth_api", __name__, url_prefix="/api/auth")


def _get_setting(key: str, default: str = "") -> str:
    row = db.session.get(PlatformSetting, key)
    return row.value if row else default


def _next_route_for_user(user: User) -> str:
    require_verify = bool(current_app.config.get("REQUIRE_EMAIL_VERIFICATION", True))
    if require_verify and not user.email_verified:
        return "/verify-email-pending"
    if user.status == "pending_approval":
        return "/pending-approval"
    if not user.onboarding_completed:
        return "/onboarding"
    return "/dashboard"


@auth_api.get("/csrf")
def get_csrf():
    return jsonify({"csrf_token": get_or_create_csrf_token()})


@auth_api.get("/me")
def me():
    user = getattr(g, "current_user", None)
    if not user:
        return jsonify({"authenticated": False, "csrf_token": get_or_create_csrf_token()})

    from app.models.community import Notification

    unread_count = Notification.query.filter_by(user_id=user.id, is_read=False).count()
    langs = [ul.language.to_dict() for ul in user.user_languages if ul.language]
    return jsonify(
        {
            "authenticated": True,
            "csrf_token": get_or_create_csrf_token(),
            "user": user.to_public_dict(include_email=True),
            "languages": langs,
            "unread_notifications": unread_count,
            "next_route": _next_route_for_user(user),
        }
    )


@auth_api.post("/register")
@limiter.limit("10 per minute")
def register():
    data = request.get_json(silent=True) or {}
    full_name = (data.get("full_name") or "").strip()
    email = normalize_email(data.get("email") or "")
    password = data.get("password") or ""
    confirm_password = data.get("confirm_password") or ""
    invite_code = (data.get("invite_code") or "").strip()

    if len(full_name) < 2 or len(full_name) > 120:
        return jsonify({"error": "Full name must be between 2 and 120 characters."}), 400
    if not is_valid_email(email):
        return jsonify({"error": "Please enter a valid email address."}), 400
    if password != confirm_password:
        return jsonify({"error": "Passwords do not match."}), 400
    ok_pw, pw_err = validate_password_strength(password)
    if not ok_pw:
        return jsonify({"error": pw_err}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "An account with this email address already exists."}), 409

    reg_mode = _get_setting("registration_mode", "invite_or_approval")
    invitation = None
    approved_via_invite = False

    if invite_code:
        invitation = Invitation.query.filter_by(code=invite_code).first()
        if not invitation or not invitation.is_usable:
            return jsonify({"error": "Invalid or expired invitation code."}), 400
        approved_via_invite = True
    elif reg_mode == "invite_only":
        return jsonify({"error": "An invitation code is required to join Codexing."}), 400
    elif reg_mode == "open":
        approved_via_invite = True

    student_role = Role.query.filter_by(name="STUDENT").first()
    if not student_role:
        return jsonify({"error": "System roles are not initialized."}), 500

    require_verify = bool(current_app.config.get("REQUIRE_EMAIL_VERIFICATION", True))
    if require_verify:
        initial_status = "pending_verification"
    elif approved_via_invite or reg_mode == "open":
        initial_status = "active"
    else:
        initial_status = "pending_approval"

    user = User(
        full_name=full_name,
        email=email,
        password_hash=hash_password(password),
        role_id=student_role.id,
        status=initial_status,
        email_verified=not require_verify,
        email_verified_at=utcnow() if not require_verify else None,
        invited_by_code=invitation.code if invitation else None,
    )
    db.session.add(user)

    if invitation:
        invitation.use_count += 1

    db.session.commit()

    dev_verify_url = None
    dev_verify_token = None
    if require_verify:
        raw_token = create_auth_token(user, "email_verify", expires_minutes=60 * 24)
        verify_url = send_verification_email(user, raw_token)
        if not is_email_configured() and current_app.config.get("FLASK_ENV") != "production":
            dev_verify_url = verify_url
            dev_verify_token = raw_token

    raw_sid, _ = create_user_session(user)
    resp_payload = {
        "message": "Registration successful.",
        "user": user.to_public_dict(include_email=True),
        "next_route": _next_route_for_user(user),
        "csrf_token": get_or_create_csrf_token(),
    }
    if dev_verify_url:
        resp_payload["dev_verification_url"] = dev_verify_url
        resp_payload["dev_verification_token"] = dev_verify_token

    resp = jsonify(resp_payload)
    resp.status_code = 201
    return attach_session_cookie(resp, raw_sid)


@auth_api.post("/verify-email")
def verify_email():
    data = request.get_json(silent=True) or {}
    raw_token = (data.get("token") or "").strip()
    user = consume_auth_token(raw_token, "email_verify")
    if not user:
        return jsonify({"error": "Invalid or expired verification token."}), 400

    reg_mode = _get_setting("registration_mode", "invite_or_approval")
    user.email_verified = True
    user.email_verified_at = utcnow()
    if user.status == "pending_verification":
        if user.invited_by_code or reg_mode == "open":
            user.status = "active"
        else:
            user.status = "pending_approval"
    db.session.commit()

    if user.status == "active":
        create_notification(
            user.id,
            "admin_announcement",
            "Welcome to Codexing",
            "Your email is verified. Choose your starting language and solve your first problem.",
            "/learn",
        )

    return jsonify(
        {
            "message": "Email verified successfully.",
            "status": user.status,
            "next_route": _next_route_for_user(user),
        }
    )


@auth_api.post("/resend-verification")
@limiter.limit("5 per minute")
def resend_verification():
    user = getattr(g, "current_user", None)
    if not user:
        data = request.get_json(silent=True) or {}
        email = normalize_email(data.get("email") or "")
        user = User.query.filter_by(email=email).first() if email else None
    if not user:
        return jsonify({"message": "If an unverified account exists, a verification link was sent."})
    if user.email_verified:
        return jsonify({"message": "Email is already verified.", "next_route": _next_route_for_user(user)})

    raw_token = create_auth_token(user, "email_verify", expires_minutes=60 * 24)
    verify_url = send_verification_email(user, raw_token)
    payload = {"message": "Verification link sent."}
    if not is_email_configured() and current_app.config.get("FLASK_ENV") != "production":
        payload["dev_verification_url"] = verify_url
        payload["dev_verification_token"] = raw_token
    return jsonify(payload)


@auth_api.post("/login")
@limiter.limit("15 per minute")
def login():
    data = request.get_json(silent=True) or {}
    email = normalize_email(data.get("email") or "")
    password = data.get("password") or ""

    user = User.query.filter_by(email=email).first()
    if not user or not verify_password(user.password_hash, password):
        return jsonify({"error": "Invalid email or password."}), 401

    if user.status == "suspended":
        return jsonify({"error": "This account has been suspended. Contact an administrator."}), 403

    raw_sid, sess = create_user_session(user)
    resp = jsonify(
        {
            "message": "Logged in successfully.",
            "user": user.to_public_dict(include_email=True),
            "next_route": _next_route_for_user(user),
            "csrf_token": sess.csrf_token,
        }
    )
    return attach_session_cookie(resp, raw_sid)


@auth_api.post("/logout")
def logout():
    revoke_current_session()
    resp = jsonify({"message": "Logged out successfully."})
    return clear_session_cookie(resp)


@auth_api.post("/forgot-password")
@limiter.limit("5 per minute")
def forgot_password():
    data = request.get_json(silent=True) or {}
    email = normalize_email(data.get("email") or "")
    email_ready = is_email_configured()
    is_prod = current_app.config.get("FLASK_ENV") == "production" and not current_app.config.get("TESTING")

    if not email_ready and is_prod:
        return jsonify(
            {
                "email_configured": False,
                "message": (
                    "Email delivery is not configured on this server yet. "
                    "Please ask your platform administrator (HOST) to generate a one-time reset link in Student Management."
                ),
            }
        )

    user = User.query.filter_by(email=email).first() if email else None
    payload = {
        "email_configured": email_ready,
        "message": "If an account exists for that email, a password reset link has been sent.",
    }

    if user and user.status != "suspended":
        raw_token = create_auth_token(user, "password_reset", expires_minutes=60)
        reset_url = send_password_reset_email(user, raw_token)
        if not email_ready and not is_prod:
            payload["dev_reset_url"] = reset_url
            payload["dev_reset_token"] = raw_token

    return jsonify(payload)


@auth_api.post("/reset-password")
@limiter.limit("10 per minute")
def reset_password():
    data = request.get_json(silent=True) or {}
    raw_token = (data.get("token") or "").strip()
    new_password = data.get("password") or ""
    confirm = data.get("confirm_password") or ""

    if new_password != confirm:
        return jsonify({"error": "Passwords do not match."}), 400
    ok_pw, pw_err = validate_password_strength(new_password)
    if not ok_pw:
        return jsonify({"error": pw_err}), 400

    user = consume_auth_token(raw_token, "password_reset")
    if not user:
        return jsonify({"error": "Invalid or expired password reset token."}), 400

    user.password_hash = hash_password(new_password)
    db.session.commit()
    revoke_all_user_sessions(user.id)
    return jsonify({"message": "Password reset successfully. Please sign in with your new password."})


@auth_api.post("/onboarding")
@login_required(allow_unonboarded=True)
def complete_onboarding():
    user = g.current_user
    data = request.get_json(silent=True) or {}
    lang_slug = (data.get("language") or "python").strip().lower()
    language = Language.query.filter_by(slug=lang_slug, is_enabled=True).first()
    if not language:
        return jsonify({"error": "Please select a supported programming language."}), 400

    user.preferred_language_id = language.id
    user.onboarding_completed = True

    existing_ul = UserLanguage.query.filter_by(user_id=user.id, language_id=language.id).first()
    for ul in user.user_languages:
        ul.is_primary = ul.language_id == language.id
    if not existing_ul:
        db.session.add(UserLanguage(user_id=user.id, language_id=language.id, is_primary=True))

    db.session.commit()
    return jsonify(
        {
            "message": "Onboarding completed.",
            "user": user.to_public_dict(include_email=True),
            "next_route": "/dashboard",
        }
    )
