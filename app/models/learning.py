from app.extensions import db
from app.models.user import utcnow


class Lesson(db.Model):
    __tablename__ = "lessons"

    id = db.Column(db.Integer, primary_key=True)
    language_id = db.Column(db.Integer, db.ForeignKey("languages.id"), nullable=False, index=True)
    module_number = db.Column(db.Integer, nullable=False, default=1, index=True)
    slug = db.Column(db.String(160), unique=True, nullable=False, index=True)
    title = db.Column(db.String(160), nullable=False)
    summary = db.Column(db.String(255), nullable=False, default="")

    explanation_markdown = db.Column(db.Text, nullable=False, default="")
    examples_json = db.Column(db.JSON, nullable=False, default=list)
    breakdown_json = db.Column(db.JSON, nullable=False, default=list)
    common_mistakes_json = db.Column(db.JSON, nullable=False, default=list)
    quiz_json = db.Column(db.JSON, nullable=False, default=list)

    practice_prompt = db.Column(db.Text, nullable=False, default="")
    practice_starter_code = db.Column(db.Text, nullable=False, default="")
    practice_expected_output = db.Column(db.Text, nullable=False, default="")
    linked_problem_id = db.Column(db.Integer, db.ForeignKey("problems.id", ondelete="SET NULL"), nullable=True)

    xp_reward = db.Column(db.Integer, nullable=False, default=5)
    is_published = db.Column(db.Boolean, nullable=False, default=True, index=True)

    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    language = db.relationship("Language", lazy="joined")
    linked_problem = db.relationship("Problem", lazy="joined")

    def to_dict(self, include_content=False, hide_quiz_answers=True):
        data = {
            "id": self.id,
            "language_id": self.language_id,
            "language": self.language.slug if self.language else None,
            "module_number": self.module_number,
            "slug": self.slug,
            "title": self.title,
            "summary": self.summary,
            "xp_reward": self.xp_reward,
            "is_published": self.is_published,
            "linked_problem": (
                {
                    "id": self.linked_problem.id,
                    "title": self.linked_problem.title,
                    "slug": self.linked_problem.slug,
                    "difficulty": self.linked_problem.difficulty,
                }
                if self.linked_problem
                else None
            ),
        }
        if include_content:
            quizzes = []
            for q in self.quiz_json or []:
                item = {
                    "question": q.get("question", ""),
                    "options": q.get("options", []),
                }
                if not hide_quiz_answers:
                    item["correct_index"] = q.get("correct_index", 0)
                    item["explanation"] = q.get("explanation", "")
                quizzes.append(item)

            data.update(
                {
                    "explanation_markdown": self.explanation_markdown,
                    "examples": self.examples_json or [],
                    "breakdown": self.breakdown_json or [],
                    "common_mistakes": self.common_mistakes_json or [],
                    "quiz": quizzes,
                    "practice_prompt": self.practice_prompt,
                    "practice_starter_code": self.practice_starter_code,
                    "practice_expected_output": self.practice_expected_output if not hide_quiz_answers else None,
                }
            )
        return data


class LessonProgress(db.Model):
    __tablename__ = "lesson_progress"
    __table_args__ = (db.UniqueConstraint("user_id", "lesson_id", name="uq_user_lesson_progress"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    lesson_id = db.Column(db.Integer, db.ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False, index=True)
    status = db.Column(db.String(24), nullable=False, default="in_progress")  # not_started, in_progress, completed
    quiz_passed = db.Column(db.Boolean, nullable=False, default=False)
    practice_passed = db.Column(db.Boolean, nullable=False, default=False)
    last_code = db.Column(db.Text, nullable=False, default="")
    completed_at = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    user = db.relationship("User")
    lesson = db.relationship("Lesson")
