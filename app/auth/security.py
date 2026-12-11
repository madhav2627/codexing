import hashlib
import re
import secrets
from datetime import timedelta
from functools import wraps

from flask import current_app, g, jsonify, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models.user import AuthToken, User, UserSession, utcnow

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def hash_password(password: str) -> str:
    return generate_password_hash(password, method="scrypt")


def verify_password(password_hash: str, password: str) -> bool:
    if not password_hash or not password:
        return False
    return check_password_hash(password_hash, password)


def validate_password_strength(password: str) -> tuple[bool, str]:
    if not password or len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return False, "Password must contain at least one letter and one number."
    return True, ""


def normalize_email(email: str) -> str:
    return (email or "").strip().lower()


def is_valid_email(email: str) -> bool:
    return bool(EMAIL_RE.match(normalize_email(email)))


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_raw_token() -> str:
    return secrets.token_urlsafe(32)


def get_or_create_csrf_token() -> str:
    if getattr(g, "current_session", None) is not None:
        return g.current_session.csrf_token
    if "_anon_csrf" not in session:
        session["_anon_csrf"] = secrets.token_urlsafe(32)
    return session["_anon_csrf"]


def verify_csrf_token() -> bool:
    # Skip CSRF validation if explicitly disabled in unit tests that opt out
    if current_app.config.get("DISABLE_CSRF_FOR_TESTS"):
        return True
    expected = get_or_create_csrf_token()
    provided = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token")
    if not provided and request.is_json:
        data = request.get_json(silent=True) or {}
        provided = data.get("csrf_token")
    if not expected or not provided:
        return False
    return secrets.compare_digest(str(expected), str(provided))


def create_user_session(user: User) -> tuple[str, UserSession]:
    raw_token = generate_raw_token()
    csrf_token = secrets.token_urlsafe(32)
    lifetime_hours = int(current_app.config.get("SESSION_LIFETIME_HOURS", 72))
    user_session = UserSession(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        csrf_token=csrf_token,
        ip_address=(request.remote_addr or "")[:64],
        user_agent=(request.headers.get("User-Agent") or "")[:255],
        expires_at=utcnow() + timedelta(hours=lifetime_hours),
    )
    db.session.add(user_session)
    user.last_login_at = utcnow()
    db.session.commit()
    return raw_token, user_session


def attach_session_cookie(response, raw_token: str):
    max_age = int(current_app.config.get("SESSION_LIFETIME_HOURS", 72)) * 3600
    response.set_cookie(
        current_app.config.get("SESSION_COOKIE_NAME", "codexing_sid"),
        raw_token,
        max_age=max_age,
        httponly=True,
        samesite=current_app.config.get("SESSION_COOKIE_SAMESITE", "Lax"),
        secure=bool(current_app.config.get("SESSION_COOKIE_SECURE", False)),
        path="/",
    )
    return response


def clear_session_cookie(response):
    response.delete_cookie(
        current_app.config.get("SESSION_COOKIE_NAME", "codexing_sid"),
        path="/",
    )
    return response


def revoke_current_session():
    sess = getattr(g, "current_session", None)
    if sess is not None and sess.revoked_at is None:
        sess.revoked_at = utcnow()
        db.session.commit()


def revoke_all_user_sessions(user_id: int, except_session_id: int | None = None):
    q = UserSession.query.filter_by(user_id=user_id, revoked_at=None)
    if except_session_id is not None:
        q = q.filter(UserSession.id != except_session_id)
    now = utcnow()
    for s in q.all():
        s.revoked_at = now
    db.session.commit()


def create_auth_token(user: User, token_type: str, expires_minutes: int = 60) -> str:
    # Invalidate prior unused tokens of same type
    existing = AuthToken.query.filter_by(user_id=user.id, token_type=token_type, used_at=None).all()
    now = utcnow()
    for tok in existing:
        tok.used_at = now

    raw_token = generate_raw_token()
    record = AuthToken(
        user_id=user.id,
        token_type=token_type,
        token_hash=hash_token(raw_token),
        expires_at=now + timedelta(minutes=expires_minutes),
    )
    db.session.add(record)
    db.session.commit()
    return raw_token


def consume_auth_token(raw_token: str, token_type: str) -> User | None:
    if not raw_token:
        return None
    record = AuthToken.query.filter_by(
        token_type=token_type,
        token_hash=hash_token(raw_token),
        used_at=None,
    ).first()
    if not record or record.expires_at <= utcnow():
        return None
    record.used_at = utcnow()
    db.session.commit()
    return record.user


def load_current_user():
    g.current_user = None
    g.current_session = None
    cookie_name = current_app.config.get("SESSION_COOKIE_NAME", "codexing_sid")
    raw_token = request.cookies.get(cookie_name)
    if not raw_token:
        return
    sess = UserSession.query.filter_by(token_hash=hash_token(raw_token)).first()
    if not sess or not sess.is_valid:
        return
    user = db.session.get(User, sess.user_id)
    if not user or user.status == "suspended":
        return
    g.current_session = sess
    g.current_user = user


def _is_api_request() -> bool:
    return request.path.startswith("/api/") or request.accept_mimetypes.best == "application/json"


def login_required(allow_unverified=False, allow_unonboarded=False):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = getattr(g, "current_user", None)
            if not user:
                if _is_api_request():
                    return jsonify({"error": "Authentication required."}), 401
                return redirect(url_for("pages.login_page", next=request.path))

            if user.status == "suspended":
                if _is_api_request():
                    return jsonify({"error": "Your account has been suspended."}), 403
                return redirect(url_for("pages.login_page"))

            require_verify = bool(current_app.config.get("REQUIRE_EMAIL_VERIFICATION", True))
            if not allow_unverified and require_verify and not user.email_verified:
                if _is_api_request():
                    return jsonify({"error": "Please verify your email address before continuing.", "code": "EMAIL_UNVERIFIED"}), 403
                return redirect(url_for("pages.verify_email_pending_page"))

            if not allow_unverified and user.status == "pending_approval":
                if _is_api_request():
                    return jsonify({"error": "Your account is awaiting administrator approval.", "code": "PENDING_APPROVAL"}), 403
                return redirect(url_for("pages.pending_approval_page"))

            if not allow_unonboarded and not user.onboarding_completed:
                if _is_api_request():
                    return jsonify({"error": "Please complete onboarding first.", "code": "ONBOARDING_REQUIRED"}), 403
                return redirect(url_for("pages.onboarding_page"))

            return fn(*args, **kwargs)

        return wrapper

    return decorator


def require_roles(*roles):
    def decorator(fn):
        @wraps(fn)
        @login_required()
        def wrapper(*args, **kwargs):
            user = g.current_user
            if user.role_name not in roles:
                if _is_api_request():
                    return jsonify({"error": "Forbidden: insufficient role privileges."}), 403
                return redirect(url_for("pages.dashboard_page"))
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def require_permission(perm_code: str):
    def decorator(fn):
        @wraps(fn)
        @login_required()
        def wrapper(*args, **kwargs):
            user = g.current_user
            if not user.has_permission(perm_code):
                if _is_api_request():
                    return jsonify({"error": f"Forbidden: missing permission '{perm_code}'."}), 403
                return redirect(url_for("pages.dashboard_page"))
            return fn(*args, **kwargs)

        return wrapper

    return decorator
