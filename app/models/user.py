from datetime import datetime, timezone
from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Role(db.Model):
    __tablename__ = "roles"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(32), unique=True, nullable=False, index=True)  # HOST, ADMIN, STUDENT
    description = db.Column(db.String(255), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    permissions = db.relationship(
        "Permission",
        secondary="role_permissions",
        back_populates="roles",
        lazy="selectin",
    )
    users = db.relationship("User", back_populates="role", lazy="dynamic")


class Permission(db.Model):
    __tablename__ = "permissions"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(64), unique=True, nullable=False, index=True)
    description = db.Column(db.String(255), nullable=False, default="")

    roles = db.relationship(
        "Role",
        secondary="role_permissions",
        back_populates="permissions",
        lazy="selectin",
    )


class RolePermission(db.Model):
    __tablename__ = "role_permissions"

    role_id = db.Column(db.Integer, db.ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)
    permission_id = db.Column(db.Integer, db.ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role_id = db.Column(db.Integer, db.ForeignKey("roles.id"), nullable=False, index=True)

    # status: pending_verification, pending_approval, active, suspended
    status = db.Column(db.String(32), nullable=False, default="pending_verification", index=True)
    email_verified = db.Column(db.Boolean, nullable=False, default=False)
    email_verified_at = db.Column(db.DateTime, nullable=True)

    onboarding_completed = db.Column(db.Boolean, nullable=False, default=False)
    preferred_language_id = db.Column(db.Integer, db.ForeignKey("languages.id"), nullable=True)

    bio = db.Column(db.Text, nullable=False, default="")
    avatar_color = db.Column(db.String(24), nullable=False, default="#3b82f6")
    theme_preference = db.Column(db.String(16), nullable=False, default="dark")
    notification_preferences = db.Column(
        db.JSON,
        nullable=False,
        default=lambda: {
            "daily_challenge": True,
            "contests": True,
            "achievements": True,
            "friend_activity": True,
            "announcements": True,
        },
    )

    total_xp = db.Column(db.Integer, nullable=False, default=0, index=True)
    current_streak = db.Column(db.Integer, nullable=False, default=0)
    best_streak = db.Column(db.Integer, nullable=False, default=0)
    last_solved_date = db.Column(db.Date, nullable=True)

    invited_by_code = db.Column(db.String(64), nullable=True)
    is_demo = db.Column(db.Boolean, nullable=False, default=False)

    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)
    last_login_at = db.Column(db.DateTime, nullable=True)

    role = db.relationship("Role", back_populates="users", lazy="joined")
    preferred_language = db.relationship("Language", foreign_keys=[preferred_language_id], lazy="joined")
    sessions = db.relationship("UserSession", back_populates="user", cascade="all, delete-orphan", lazy="dynamic")
    user_languages = db.relationship("UserLanguage", back_populates="user", cascade="all, delete-orphan", lazy="selectin")

    @property
    def role_name(self):
        return self.role.name if self.role else "STUDENT"

    @property
    def first_name(self):
        return (self.full_name or "Coder").strip().split()[0]

    @property
    def initials(self):
        parts = [p for p in (self.full_name or "U").strip().split() if p]
        if len(parts) >= 2:
            return (parts[0][0] + parts[-1][0]).upper()
        return parts[0][:2].upper() if parts else "U"

    @property
    def is_admin_or_host(self):
        return self.role_name in ("HOST", "ADMIN")

    @property
    def is_host(self):
        return self.role_name == "HOST"

    def has_permission(self, code):
        if self.role_name == "HOST":
            return True
        return any(p.code == code for p in (self.role.permissions if self.role else []))

    def to_public_dict(self, include_email=False):
        data = {
            "id": self.id,
            "full_name": self.full_name,
            "first_name": self.first_name,
            "initials": self.initials,
            "avatar_color": self.avatar_color,
            "bio": self.bio,
            "role": self.role_name,
            "status": self.status,
            "total_xp": self.total_xp,
            "current_streak": self.current_streak,
            "best_streak": self.best_streak,
            "preferred_language": self.preferred_language.to_dict() if self.preferred_language else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_email:
            data["email"] = self.email
            data["email_verified"] = self.email_verified
            data["onboarding_completed"] = self.onboarding_completed
            data["theme_preference"] = self.theme_preference
            data["notification_preferences"] = self.notification_preferences
        return data


class UserSession(db.Model):
    __tablename__ = "user_sessions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash = db.Column(db.String(128), unique=True, nullable=False, index=True)
    csrf_token = db.Column(db.String(128), nullable=False)
    ip_address = db.Column(db.String(64), nullable=False, default="")
    user_agent = db.Column(db.String(255), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)
    revoked_at = db.Column(db.DateTime, nullable=True)

    user = db.relationship("User", back_populates="sessions")

    @property
    def is_valid(self):
        return self.revoked_at is None and self.expires_at > utcnow()


class AuthToken(db.Model):
    __tablename__ = "auth_tokens"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_type = db.Column(db.String(32), nullable=False, index=True)  # email_verify, password_reset
    token_hash = db.Column(db.String(128), unique=True, nullable=False, index=True)
    expires_at = db.Column(db.DateTime, nullable=False)
    used_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User")


class Invitation(db.Model):
    __tablename__ = "invitations"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(64), unique=True, nullable=False, index=True)
    note = db.Column(db.String(255), nullable=False, default="")
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    max_uses = db.Column(db.Integer, nullable=True)  # None = unlimited
    use_count = db.Column(db.Integer, nullable=False, default=0)
    expires_at = db.Column(db.DateTime, nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    created_by = db.relationship("User", foreign_keys=[created_by_id])

    @property
    def is_usable(self):
        if not self.is_active:
            return False
        if self.expires_at and self.expires_at <= utcnow():
            return False
        if self.max_uses is not None and self.use_count >= self.max_uses:
            return False
        return True

    def to_dict(self):
        return {
            "id": self.id,
            "code": self.code,
            "note": self.note,
            "max_uses": self.max_uses,
            "use_count": self.use_count,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "is_active": self.is_active,
            "is_usable": self.is_usable,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class PlatformSetting(db.Model):
    __tablename__ = "platform_settings"

    key = db.Column(db.String(64), primary_key=True)
    value = db.Column(db.Text, nullable=False, default="")
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)
