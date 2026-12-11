from app.extensions import db
from app.models.user import utcnow


class ProblemCategory(db.Model):
    __tablename__ = "problem_categories"

    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(64), unique=True, nullable=False, index=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    description = db.Column(db.String(255), nullable=False, default="")
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    problems = db.relationship("Problem", back_populates="category", lazy="dynamic")

    def to_dict(self):
        return {
            "id": self.id,
            "slug": self.slug,
            "name": self.name,
            "description": self.description,
            "sort_order": self.sort_order,
        }


class ProblemTag(db.Model):
    __tablename__ = "problem_tags"

    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(64), unique=True, nullable=False, index=True)
    name = db.Column(db.String(64), unique=True, nullable=False)

    problems = db.relationship("Problem", secondary="problem_tag_map", back_populates="tags")

    def to_dict(self):
        return {"id": self.id, "slug": self.slug, "name": self.name}


class ProblemTagMap(db.Model):
    __tablename__ = "problem_tag_map"

    problem_id = db.Column(db.Integer, db.ForeignKey("problems.id", ondelete="CASCADE"), primary_key=True)
    tag_id = db.Column(db.Integer, db.ForeignKey("problem_tags.id", ondelete="CASCADE"), primary_key=True)


class Problem(db.Model):
    __tablename__ = "problems"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    slug = db.Column(db.String(160), unique=True, nullable=False, index=True)
    category_id = db.Column(db.Integer, db.ForeignKey("problem_categories.id"), nullable=False, index=True)
    language_id = db.Column(db.Integer, db.ForeignKey("languages.id"), nullable=False, index=True)

    difficulty = db.Column(db.String(16), nullable=False, default="easy", index=True)  # easy, medium, hard
    xp_reward = db.Column(db.Integer, nullable=False, default=10)
    status = db.Column(db.String(20), nullable=False, default="draft", index=True)  # draft, published, archived

    case_study = db.Column(db.Text, nullable=False, default="")
    description = db.Column(db.Text, nullable=False)
    input_format = db.Column(db.Text, nullable=False, default="")
    output_format = db.Column(db.Text, nullable=False, default="")
    constraints = db.Column(db.Text, nullable=False, default="")
    sample_input = db.Column(db.Text, nullable=False, default="")
    sample_output = db.Column(db.Text, nullable=False, default="")
    explanation = db.Column(db.Text, nullable=False, default="")
    hints_json = db.Column(db.JSON, nullable=False, default=list)
    starter_code = db.Column(db.Text, nullable=False, default="")

    time_limit = db.Column(db.Float, nullable=False, default=2.0)
    memory_limit_kb = db.Column(db.Integer, nullable=False, default=131072)

    author_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    is_demo = db.Column(db.Boolean, nullable=False, default=False)

    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    category = db.relationship("ProblemCategory", back_populates="problems", lazy="joined")
    language = db.relationship("Language", lazy="joined")
    tags = db.relationship("ProblemTag", secondary="problem_tag_map", back_populates="problems", lazy="selectin")
    public_test_cases = db.relationship(
        "PublicTestCase",
        back_populates="problem",
        order_by="PublicTestCase.sort_order",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    hidden_test_cases = db.relationship(
        "HiddenTestCase",
        back_populates="problem",
        order_by="HiddenTestCase.sort_order",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    reference_solutions = db.relationship(
        "ReferenceSolution",
        back_populates="problem",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def to_student_dict(self, include_details=False):
        data = {
            "id": self.id,
            "title": self.title,
            "slug": self.slug,
            "category": self.category.to_dict() if self.category else None,
            "language": self.language.to_dict() if self.language else None,
            "difficulty": self.difficulty,
            "xp_reward": self.xp_reward,
            "tags": [t.name for t in self.tags],
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_details:
            data.update(
                {
                    "case_study": self.case_study,
                    "description": self.description,
                    "input_format": self.input_format,
                    "output_format": self.output_format,
                    "constraints": self.constraints,
                    "sample_input": self.sample_input,
                    "sample_output": self.sample_output,
                    "explanation": self.explanation,
                    "hints": self.hints_json or [],
                    "starter_code": self.starter_code or (self.language.starter_template if self.language else ""),
                    "time_limit": self.time_limit,
                    "memory_limit_kb": self.memory_limit_kb,
                    "public_test_cases": [tc.to_dict() for tc in self.public_test_cases],
                    "hidden_test_case_count": len(self.hidden_test_cases),
                }
            )
        return data

    def to_admin_dict(self):
        # Strictly for HOST/ADMIN routes only — includes hidden test cases and reference solutions.
        data = self.to_student_dict(include_details=True)
        data.update(
            {
                "status": self.status,
                "category_id": self.category_id,
                "language_id": self.language_id,
                "hidden_test_cases": [tc.to_dict() for tc in self.hidden_test_cases],
                "reference_solutions": [rs.to_dict() for rs in self.reference_solutions],
                "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            }
        )
        return data


class PublicTestCase(db.Model):
    __tablename__ = "public_test_cases"

    id = db.Column(db.Integer, primary_key=True)
    problem_id = db.Column(db.Integer, db.ForeignKey("problems.id", ondelete="CASCADE"), nullable=False, index=True)
    input_data = db.Column(db.Text, nullable=False, default="")
    expected_output = db.Column(db.Text, nullable=False)
    explanation = db.Column(db.Text, nullable=False, default="")
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    time_limit = db.Column(db.Float, nullable=True)
    memory_limit_kb = db.Column(db.Integer, nullable=True)

    problem = db.relationship("Problem", back_populates="public_test_cases")

    def to_dict(self):
        return {
            "id": self.id,
            "input_data": self.input_data,
            "expected_output": self.expected_output,
            "explanation": self.explanation,
            "sort_order": self.sort_order,
            "time_limit": self.time_limit,
            "memory_limit_kb": self.memory_limit_kb,
        }


class HiddenTestCase(db.Model):
    __tablename__ = "hidden_test_cases"

    id = db.Column(db.Integer, primary_key=True)
    problem_id = db.Column(db.Integer, db.ForeignKey("problems.id", ondelete="CASCADE"), nullable=False, index=True)
    input_data = db.Column(db.Text, nullable=False, default="")
    expected_output = db.Column(db.Text, nullable=False)
    weight = db.Column(db.Integer, nullable=False, default=1)
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    time_limit = db.Column(db.Float, nullable=True)
    memory_limit_kb = db.Column(db.Integer, nullable=True)

    problem = db.relationship("Problem", back_populates="hidden_test_cases")

    def to_dict(self):
        return {
            "id": self.id,
            "input_data": self.input_data,
            "expected_output": self.expected_output,
            "weight": self.weight,
            "sort_order": self.sort_order,
            "time_limit": self.time_limit,
            "memory_limit_kb": self.memory_limit_kb,
        }


class ReferenceSolution(db.Model):
    __tablename__ = "reference_solutions"
    __table_args__ = (db.UniqueConstraint("problem_id", "language_id", name="uq_ref_solution_problem_lang"),)

    id = db.Column(db.Integer, primary_key=True)
    problem_id = db.Column(db.Integer, db.ForeignKey("problems.id", ondelete="CASCADE"), nullable=False, index=True)
    language_id = db.Column(db.Integer, db.ForeignKey("languages.id"), nullable=False)
    code = db.Column(db.Text, nullable=False)
    explanation = db.Column(db.Text, nullable=False, default="")
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    problem = db.relationship("Problem", back_populates="reference_solutions")
    language = db.relationship("Language", lazy="joined")

    def to_dict(self):
        return {
            "id": self.id,
            "problem_id": self.problem_id,
            "language_id": self.language_id,
            "language": self.language.slug if self.language else None,
            "code": self.code,
            "explanation": self.explanation,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
