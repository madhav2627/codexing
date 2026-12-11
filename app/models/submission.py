from app.extensions import db
from app.models.user import utcnow


class Submission(db.Model):
    __tablename__ = "submissions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    problem_id = db.Column(db.Integer, db.ForeignKey("problems.id", ondelete="CASCADE"), nullable=False, index=True)
    language_id = db.Column(db.Integer, db.ForeignKey("languages.id"), nullable=False)

    code = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(32), nullable=False, index=True)
    passed_test_cases = db.Column(db.Integer, nullable=False, default=0)
    total_test_cases = db.Column(db.Integer, nullable=False, default=0)
    execution_time_ms = db.Column(db.Integer, nullable=False, default=0)
    memory_kb = db.Column(db.Integer, nullable=False, default=0)
    error_message = db.Column(db.Text, nullable=False, default="")
    test_results_json = db.Column(db.JSON, nullable=False, default=list)

    xp_awarded = db.Column(db.Integer, nullable=False, default=0)
    is_first_accept = db.Column(db.Boolean, nullable=False, default=False)
    execution_engine = db.Column(db.String(32), nullable=False, default="judge0")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    user = db.relationship("User")
    problem = db.relationship("Problem")
    language = db.relationship("Language", lazy="joined")

    def to_dict(self, include_code=False):
        data = {
            "id": self.id,
            "user_id": self.user_id,
            "problem_id": self.problem_id,
            "problem_title": self.problem.title if self.problem else None,
            "problem_slug": self.problem.slug if self.problem else None,
            "language": self.language.display_name if self.language else None,
            "language_slug": self.language.slug if self.language else None,
            "status": self.status,
            "passed_test_cases": self.passed_test_cases,
            "total_test_cases": self.total_test_cases,
            "execution_time_ms": self.execution_time_ms,
            "memory_kb": self.memory_kb,
            "error_message": self.error_message,
            "test_results": self.test_results_json or [],
            "xp_awarded": self.xp_awarded,
            "is_first_accept": self.is_first_accept,
            "execution_engine": self.execution_engine,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_code:
            data["code"] = self.code
        return data


class XPTransaction(db.Model):
    __tablename__ = "xp_transactions"
    __table_args__ = (
        db.UniqueConstraint("user_id", "source_type", "source_id", name="uq_xp_once_per_source"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    amount = db.Column(db.Integer, nullable=False)
    # source_type: problem_solve, daily_challenge, lesson, admin_adjustment
    source_type = db.Column(db.String(32), nullable=False, index=True)
    source_id = db.Column(db.Integer, nullable=False)
    description = db.Column(db.String(255), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    user = db.relationship("User")

    def to_dict(self):
        return {
            "id": self.id,
            "amount": self.amount,
            "source_type": self.source_type,
            "source_id": self.source_id,
            "description": self.description,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Achievement(db.Model):
    __tablename__ = "achievements"

    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(64), unique=True, nullable=False, index=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(255), nullable=False)
    icon_name = db.Column(db.String(40), nullable=False, default="award")
    criteria_type = db.Column(db.String(40), nullable=False)
    criteria_value = db.Column(db.Integer, nullable=False, default=1)
    sort_order = db.Column(db.Integer, nullable=False, default=0)

    def to_dict(self):
        return {
            "id": self.id,
            "slug": self.slug,
            "title": self.title,
            "description": self.description,
            "icon_name": self.icon_name,
            "criteria_type": self.criteria_type,
            "criteria_value": self.criteria_value,
        }


class UserAchievement(db.Model):
    __tablename__ = "user_achievements"
    __table_args__ = (db.UniqueConstraint("user_id", "achievement_id", name="uq_user_achievement"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    achievement_id = db.Column(db.Integer, db.ForeignKey("achievements.id", ondelete="CASCADE"), nullable=False)
    unlocked_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User")
    achievement = db.relationship("Achievement", lazy="joined")


class DailyChallenge(db.Model):
    __tablename__ = "daily_challenges"

    id = db.Column(db.Integer, primary_key=True)
    challenge_date = db.Column(db.Date, unique=True, nullable=False, index=True)
    problem_id = db.Column(db.Integer, db.ForeignKey("problems.id", ondelete="CASCADE"), nullable=False)
    bonus_xp = db.Column(db.Integer, nullable=False, default=10)
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    problem = db.relationship("Problem", lazy="joined")
