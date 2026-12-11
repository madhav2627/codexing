from app.extensions import db
from app.models.user import utcnow


class Contest(db.Model):
    __tablename__ = "contests"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    slug = db.Column(db.String(160), unique=True, nullable=False, index=True)
    description = db.Column(db.Text, nullable=False, default="")
    start_time = db.Column(db.DateTime, nullable=False, index=True)
    end_time = db.Column(db.DateTime, nullable=False, index=True)
    manual_status = db.Column(db.String(24), nullable=True)  # optional override: scheduled, active, ended
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    contest_problems = db.relationship(
        "ContestProblem",
        back_populates="contest",
        order_by="ContestProblem.sort_order",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    participants = db.relationship(
        "ContestParticipant",
        back_populates="contest",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    @property
    def computed_status(self):
        now = utcnow()
        if self.manual_status == "ended":
            return "ended"
        if self.manual_status == "active" and now <= self.end_time:
            return "active"
        if now < self.start_time:
            return "upcoming"
        if self.start_time <= now <= self.end_time:
            return "active"
        return "ended"

    @property
    def duration_minutes(self):
        delta = self.end_time - self.start_time
        return max(1, int(delta.total_seconds() // 60))

    def to_dict(self, include_problems=False):
        data = {
            "id": self.id,
            "title": self.title,
            "slug": self.slug,
            "description": self.description,
            "start_time": self.start_time.isoformat() + "Z",
            "end_time": self.end_time.isoformat() + "Z",
            "duration_minutes": self.duration_minutes,
            "status": self.computed_status,
            "manual_status": self.manual_status,
            "problem_count": len(self.contest_problems),
            "participant_count": self.participants.count(),
        }
        if include_problems:
            data["problems"] = [
                {
                    "id": cp.problem.id,
                    "title": cp.problem.title,
                    "slug": cp.problem.slug,
                    "difficulty": cp.problem.difficulty,
                    "points": cp.points,
                    "sort_order": cp.sort_order,
                }
                for cp in self.contest_problems
                if cp.problem
            ]
        return data


class ContestProblem(db.Model):
    __tablename__ = "contest_problems"
    __table_args__ = (db.UniqueConstraint("contest_id", "problem_id", name="uq_contest_problem"),)

    id = db.Column(db.Integer, primary_key=True)
    contest_id = db.Column(db.Integer, db.ForeignKey("contests.id", ondelete="CASCADE"), nullable=False, index=True)
    problem_id = db.Column(db.Integer, db.ForeignKey("problems.id", ondelete="CASCADE"), nullable=False)
    points = db.Column(db.Integer, nullable=False, default=100)
    sort_order = db.Column(db.Integer, nullable=False, default=0)

    contest = db.relationship("Contest", back_populates="contest_problems")
    problem = db.relationship("Problem", lazy="joined")


class ContestParticipant(db.Model):
    __tablename__ = "contest_participants"
    __table_args__ = (db.UniqueConstraint("contest_id", "user_id", name="uq_contest_participant"),)

    id = db.Column(db.Integer, primary_key=True)
    contest_id = db.Column(db.Integer, db.ForeignKey("contests.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    registered_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    contest = db.relationship("Contest", back_populates="participants")
    user = db.relationship("User", lazy="joined")


class ContestSubmission(db.Model):
    __tablename__ = "contest_submissions"

    id = db.Column(db.Integer, primary_key=True)
    contest_id = db.Column(db.Integer, db.ForeignKey("contests.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    problem_id = db.Column(db.Integer, db.ForeignKey("problems.id", ondelete="CASCADE"), nullable=False, index=True)
    submission_id = db.Column(db.Integer, db.ForeignKey("submissions.id", ondelete="CASCADE"), nullable=False)
    status = db.Column(db.String(32), nullable=False)
    score_awarded = db.Column(db.Integer, nullable=False, default=0)
    submitted_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    contest = db.relationship("Contest")
    user = db.relationship("User", lazy="joined")
    problem = db.relationship("Problem", lazy="joined")
    submission = db.relationship("Submission", lazy="joined")
