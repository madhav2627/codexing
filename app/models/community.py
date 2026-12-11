from app.extensions import db
from app.models.user import utcnow


class Discussion(db.Model):
    __tablename__ = "discussions"

    id = db.Column(db.Integer, primary_key=True)
    author_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    problem_id = db.Column(db.Integer, db.ForeignKey("problems.id", ondelete="SET NULL"), nullable=True, index=True)
    category = db.Column(db.String(32), nullable=False, default="general", index=True)
    title = db.Column(db.String(180), nullable=False)
    body = db.Column(db.Text, nullable=False)
    is_pinned = db.Column(db.Boolean, nullable=False, default=False)
    is_locked = db.Column(db.Boolean, nullable=False, default=False)
    is_deleted = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    author = db.relationship("User", lazy="joined")
    problem = db.relationship("Problem", lazy="joined")
    comments = db.relationship(
        "Comment",
        back_populates="discussion",
        order_by="Comment.created_at",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def to_dict(self, include_comments=False):
        active_comments = [c for c in self.comments if not c.is_deleted]
        data = {
            "id": self.id,
            "author": self.author.to_public_dict() if self.author else None,
            "problem": (
                {"id": self.problem.id, "title": self.problem.title, "slug": self.problem.slug}
                if self.problem
                else None
            ),
            "category": self.category,
            "title": self.title,
            "body": self.body,
            "is_pinned": self.is_pinned,
            "is_locked": self.is_locked,
            "comment_count": len(active_comments),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_comments:
            data["comments"] = [c.to_dict() for c in active_comments]
        return data


class Comment(db.Model):
    __tablename__ = "comments"

    id = db.Column(db.Integer, primary_key=True)
    discussion_id = db.Column(db.Integer, db.ForeignKey("discussions.id", ondelete="CASCADE"), nullable=False, index=True)
    author_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    body = db.Column(db.Text, nullable=False)
    is_deleted = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    discussion = db.relationship("Discussion", back_populates="comments")
    author = db.relationship("User", lazy="joined")

    def to_dict(self):
        return {
            "id": self.id,
            "discussion_id": self.discussion_id,
            "author": self.author.to_public_dict() if self.author else None,
            "body": self.body,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    type = db.Column(db.String(40), nullable=False, default="info")
    title = db.Column(db.String(160), nullable=False)
    message = db.Column(db.Text, nullable=False, default="")
    link = db.Column(db.String(255), nullable=False, default="")
    is_read = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    user = db.relationship("User")

    def to_dict(self):
        return {
            "id": self.id,
            "type": self.type,
            "title": self.title,
            "message": self.message,
            "link": self.link,
            "is_read": self.is_read,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ActivityFeed(db.Model):
    __tablename__ = "activity_feed"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    activity_type = db.Column(db.String(40), nullable=False, index=True)
    title = db.Column(db.String(180), nullable=False)
    description = db.Column(db.String(255), nullable=False, default="")
    link = db.Column(db.String(255), nullable=False, default="")
    metadata_json = db.Column(db.JSON, nullable=False, default=dict)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    user = db.relationship("User", lazy="joined")

    def to_dict(self):
        return {
            "id": self.id,
            "user": self.user.to_public_dict() if self.user else None,
            "activity_type": self.activity_type,
            "title": self.title,
            "description": self.description,
            "link": self.link,
            "metadata": self.metadata_json or {},
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class CodeSnippet(db.Model):
    __tablename__ = "code_snippets"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    language_id = db.Column(db.Integer, db.ForeignKey("languages.id"), nullable=False)
    title = db.Column(db.String(140), nullable=False)
    code = db.Column(db.Text, nullable=False, default="")
    stdin = db.Column(db.Text, nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    language = db.relationship("Language", lazy="joined")

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "language": self.language.slug if self.language else "python",
            "language_name": self.language.display_name if self.language else "Python",
            "code": self.code,
            "stdin": self.stdin,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class IDESession(db.Model):
    __tablename__ = "ide_sessions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    language_id = db.Column(db.Integer, db.ForeignKey("languages.id"), nullable=False)
    title = db.Column(db.String(140), nullable=False, default="Practice Session")
    code = db.Column(db.Text, nullable=False, default="")
    stdin = db.Column(db.Text, nullable=False, default="")
    last_output = db.Column(db.Text, nullable=False, default="")
    last_status = db.Column(db.String(40), nullable=False, default="idle")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    language = db.relationship("Language", lazy="joined")

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "language": self.language.slug if self.language else "python",
            "language_name": self.language.display_name if self.language else "Python",
            "code": self.code,
            "stdin": self.stdin,
            "last_output": self.last_output,
            "last_status": self.last_status,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
