from app.extensions import db
from app.models.user import utcnow


class Language(db.Model):
    __tablename__ = "languages"

    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(32), unique=True, nullable=False, index=True)  # python, c, cpp, java, javascript
    name = db.Column(db.String(64), nullable=False)
    display_name = db.Column(db.String(64), nullable=False)
    judge0_id = db.Column(db.Integer, nullable=False)
    monaco_language = db.Column(db.String(32), nullable=False)
    file_extension = db.Column(db.String(16), nullable=False)
    starter_template = db.Column(db.Text, nullable=False, default="")
    is_enabled = db.Column(db.Boolean, nullable=False, default=True)
    is_recommended = db.Column(db.Boolean, nullable=False, default=False)
    has_curriculum = db.Column(db.Boolean, nullable=False, default=False)
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "slug": self.slug,
            "name": self.name,
            "display_name": self.display_name,
            "judge0_id": self.judge0_id,
            "monaco_language": self.monaco_language,
            "file_extension": self.file_extension,
            "starter_template": self.starter_template,
            "is_enabled": self.is_enabled,
            "is_recommended": self.is_recommended,
            "has_curriculum": self.has_curriculum,
            "sort_order": self.sort_order,
        }


class UserLanguage(db.Model):
    __tablename__ = "user_languages"
    __table_args__ = (db.UniqueConstraint("user_id", "language_id", name="uq_user_language"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    language_id = db.Column(db.Integer, db.ForeignKey("languages.id", ondelete="CASCADE"), nullable=False, index=True)
    is_primary = db.Column(db.Boolean, nullable=False, default=False)
    added_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="user_languages")
    language = db.relationship("Language", lazy="joined")
