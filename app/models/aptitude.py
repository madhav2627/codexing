from app.extensions import db
from app.models.user import utcnow


class AptitudeCategory(db.Model):
    __tablename__ = "aptitude_categories"

    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(64), unique=True, nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    subtitle = db.Column(db.String(200), nullable=False, default="")
    description = db.Column(db.Text, nullable=False, default="")
    icon_name = db.Column(db.String(40), nullable=False, default="calculator")
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    status = db.Column(db.String(24), nullable=False, default="published", server_default="published", index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=True, default=utcnow, onupdate=utcnow)

    modules = db.relationship(
        "AptitudeModule",
        back_populates="category",
        cascade="all, delete-orphan",
        order_by="AptitudeModule.sort_order",
    )
    topics = db.relationship(
        "AptitudeTopic",
        back_populates="category",
        cascade="all, delete-orphan",
        order_by="AptitudeTopic.sort_order",
    )

    def to_dict(self):
        return {
            "id": self.id,
            "slug": self.slug,
            "name": self.name,
            "subtitle": self.subtitle,
            "description": self.description,
            "icon_name": self.icon_name,
            "sort_order": self.sort_order,
            "status": self.status or "published",
        }


class AptitudeModule(db.Model):
    __tablename__ = "aptitude_modules"

    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(db.Integer, db.ForeignKey("aptitude_categories.id", ondelete="CASCADE"), nullable=False, index=True)
    code = db.Column(db.String(12), nullable=False, default="A")
    slug = db.Column(db.String(120), unique=True, nullable=False, index=True)
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    sort_order = db.Column(db.Integer, nullable=False, default=0)

    category = db.relationship("AptitudeCategory", back_populates="modules")
    topics = db.relationship(
        "AptitudeTopic",
        back_populates="module",
        cascade="all, delete-orphan",
        order_by="AptitudeTopic.sort_order",
    )

    def to_dict(self):
        return {
            "id": self.id,
            "category_id": self.category_id,
            "code": self.code,
            "slug": self.slug,
            "title": self.title,
            "description": self.description,
            "sort_order": self.sort_order,
        }


class AptitudeTopic(db.Model):
    __tablename__ = "aptitude_topics"

    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(db.Integer, db.ForeignKey("aptitude_categories.id", ondelete="CASCADE"), nullable=False, index=True)
    module_id = db.Column(db.Integer, db.ForeignKey("aptitude_modules.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_number = db.Column(db.Integer, nullable=False, default=1)
    slug = db.Column(db.String(160), unique=True, nullable=False, index=True)
    title = db.Column(db.String(180), nullable=False)
    summary = db.Column(db.String(255), nullable=False, default="")

    # Core, Intermediate, Advanced
    priority_level = db.Column(db.String(24), nullable=False, default="Core", index=True)
    difficulty = db.Column(db.String(24), nullable=False, default="mixed", server_default="mixed")
    subtopics_json = db.Column(db.JSON, nullable=False, default=list, server_default="[]")
    learning_objectives_json = db.Column(db.JSON, nullable=False, default=list, server_default="[]")
    prerequisite_slugs_json = db.Column(db.JSON, nullable=False, default=list)

    # Concept Learning Content
    definition = db.Column(db.Text, nullable=False, default="")
    formulas_rules_json = db.Column(db.JSON, nullable=False, default=list)
    step_by_step_method = db.Column(db.Text, nullable=False, default="")
    shortcuts_json = db.Column(db.JSON, nullable=False, default=list)
    solved_examples_json = db.Column(db.JSON, nullable=False, default=list)
    common_mistakes_json = db.Column(db.JSON, nullable=False, default=list)
    exam_tips_json = db.Column(db.JSON, nullable=False, default=list)

    status = db.Column(db.String(24), nullable=False, default="published", server_default="published", index=True)
    is_published = db.Column(db.Boolean, nullable=False, default=True, index=True)
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    category = db.relationship("AptitudeCategory", back_populates="topics", lazy="joined")
    module = db.relationship("AptitudeModule", back_populates="topics", lazy="joined")
    questions = db.relationship(
        "AptitudeQuestion",
        back_populates="topic",
        cascade="all, delete-orphan",
        order_by="AptitudeQuestion.id",
    )

    def to_dict(self, include_content=False):
        data = {
            "id": self.id,
            "category_id": self.category_id,
            "category_slug": self.category.slug if self.category else None,
            "category_name": self.category.name if self.category else None,
            "module_id": self.module_id,
            "module_code": self.module.code if self.module else None,
            "module_title": self.module.title if self.module else None,
            "topic_number": self.topic_number,
            "slug": self.slug,
            "title": self.title,
            "summary": self.summary,
            "priority_level": self.priority_level,
            "difficulty": self.difficulty or "mixed",
            "subtopics": self.subtopics_json or [],
            "learning_objectives": self.learning_objectives_json or [],
            "prerequisite_slugs": self.prerequisite_slugs_json or [],
            "status": self.status or ("published" if self.is_published else "draft"),
            "is_published": self.is_published,
            "sort_order": self.sort_order,
        }
        if include_content:
            data.update(
                {
                    "definition": self.definition,
                    "formulas_rules": self.formulas_rules_json or [],
                    "step_by_step_method": self.step_by_step_method,
                    "shortcuts": self.shortcuts_json or [],
                    "solved_examples": self.solved_examples_json or [],
                    "common_mistakes": self.common_mistakes_json or [],
                    "exam_tips": self.exam_tips_json or [],
                }
            )
        return data


class AptitudeUploadedDocument(db.Model):
    __tablename__ = "aptitude_uploaded_documents"

    id = db.Column(db.Integer, primary_key=True)
    uploaded_by_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    # pdf_questions, mock_paper, mock_answer_key, mock_explanations, bulk_questions
    purpose = db.Column(db.String(32), nullable=False, index=True)
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False)
    mime_type = db.Column(db.String(120), nullable=False, default="application/octet-stream")
    file_size_bytes = db.Column(db.Integer, nullable=False, default=0)
    sha256_hash = db.Column(db.String(64), nullable=False, index=True)
    page_count = db.Column(db.Integer, nullable=False, default=1)
    extraction_status = db.Column(db.String(32), nullable=False, default="completed")
    extraction_summary_json = db.Column(db.JSON, nullable=False, default=dict)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    uploaded_by = db.relationship("User")

    def to_dict(self):
        return {
            "id": self.id,
            "purpose": self.purpose,
            "original_filename": self.original_filename,
            "mime_type": self.mime_type,
            "file_size_bytes": self.file_size_bytes,
            "sha256_hash": self.sha256_hash,
            "page_count": self.page_count,
            "extraction_status": self.extraction_status,
            "extraction_summary": self.extraction_summary_json or {},
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class AptitudeQuestion(db.Model):
    __tablename__ = "aptitude_questions"

    id = db.Column(db.Integer, primary_key=True)
    topic_id = db.Column(db.Integer, db.ForeignKey("aptitude_topics.id", ondelete="CASCADE"), nullable=False, index=True)
    module_id = db.Column(db.Integer, db.ForeignKey("aptitude_modules.id", ondelete="SET NULL"), nullable=True, index=True)
    category_id = db.Column(db.Integer, db.ForeignKey("aptitude_categories.id", ondelete="CASCADE"), nullable=False, index=True)
    slug = db.Column(db.String(180), unique=True, nullable=False, index=True)
    subtopic = db.Column(db.String(160), nullable=False, default="", server_default="")

    # mcq or numerical
    question_type = db.Column(db.String(20), nullable=False, default="mcq")
    # easy, medium, hard
    difficulty = db.Column(db.String(16), nullable=False, default="easy", index=True)
    prompt = db.Column(db.Text, nullable=False)
    visual_spec_json = db.Column(db.JSON, nullable=True)

    options_json = db.Column(db.JSON, nullable=False, default=list)
    correct_option_index = db.Column(db.Integer, nullable=True)
    numerical_answer = db.Column(db.Float, nullable=True)
    numerical_tolerance = db.Column(db.Float, nullable=False, default=0.01)

    hint = db.Column(db.Text, nullable=False, default="")
    explanation = db.Column(db.Text, nullable=False, default="")
    approach = db.Column(db.Text, nullable=False, default="")
    shortcut = db.Column(db.Text, nullable=False, default="")
    wrong_options_note = db.Column(db.Text, nullable=False, default="")

    time_limit_seconds = db.Column(db.Integer, nullable=True, default=60, server_default="60")
    marks = db.Column(db.Float, nullable=False, default=1.0, server_default="1.0")
    negative_marks = db.Column(db.Float, nullable=False, default=0.0, server_default="0.0")
    tags_json = db.Column(db.JSON, nullable=False, default=list, server_default="[]")

    xp_value = db.Column(db.Integer, nullable=False, default=3)
    status = db.Column(db.String(24), nullable=False, default="published", server_default="published", index=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    source_document_id = db.Column(db.Integer, db.ForeignKey("aptitude_uploaded_documents.id", ondelete="SET NULL"), nullable=True)
    source_page_number = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=True, default=utcnow, onupdate=utcnow)

    topic = db.relationship("AptitudeTopic", back_populates="questions", lazy="joined")
    module = db.relationship("AptitudeModule", lazy="joined")
    category = db.relationship("AptitudeCategory", lazy="joined")

    def to_dict(self, include_solution=False):
        effective_mod_id = self.module_id or (self.topic.module_id if self.topic else None)
        effective_mod_title = self.module.title if self.module else (self.topic.module.title if self.topic and self.topic.module else None)
        data = {
            "id": self.id,
            "topic_id": self.topic_id,
            "topic_slug": self.topic.slug if self.topic else None,
            "topic_title": self.topic.title if self.topic else None,
            "module_id": effective_mod_id,
            "module_title": effective_mod_title,
            "category_id": self.category_id,
            "category_slug": self.category.slug if self.category else None,
            "category_name": self.category.name if self.category else None,
            "slug": self.slug,
            "subtopic": self.subtopic or "",
            "question_type": self.question_type,
            "difficulty": self.difficulty,
            "prompt": self.prompt,
            "visual_spec": self.visual_spec_json,
            "options": self.options_json if self.question_type == "mcq" else [],
            "time_limit_seconds": self.time_limit_seconds or 60,
            "marks": float(self.marks or 1.0),
            "negative_marks": float(self.negative_marks or 0.0),
            "tags": self.tags_json or [],
            "xp_value": self.xp_value,
            "status": self.status or ("published" if self.is_active else "draft"),
            "is_active": self.is_active,
            "source_document_id": self.source_document_id,
            "source_page_number": self.source_page_number,
            "has_hint": bool(self.hint or (self.topic and (self.topic.shortcuts_json or self.topic.formulas_rules_json))),
        }
        if include_solution:
            data.update(
                {
                    "correct_option_index": self.correct_option_index,
                    "numerical_answer": self.numerical_answer,
                    "numerical_tolerance": float(self.numerical_tolerance or 0.01),
                    "hint": self.hint,
                    "explanation": self.explanation,
                    "approach": self.approach,
                    "shortcut": self.shortcut,
                    "wrong_options_note": self.wrong_options_note,
                }
            )
        return data


class AptitudeMockTest(db.Model):
    __tablename__ = "aptitude_mock_tests"

    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(180), unique=True, nullable=False, index=True)
    title = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    # quant_sectional, logical_sectional, verbal_sectional, mixed, full_mock
    test_type = db.Column(db.String(32), nullable=False, default="mixed", index=True)
    category_id = db.Column(db.Integer, db.ForeignKey("aptitude_categories.id", ondelete="SET NULL"), nullable=True)

    question_ids_json = db.Column(db.JSON, nullable=False, default=list)
    question_snapshot_json = db.Column(db.JSON, nullable=False, default=list)
    category_distribution_json = db.Column(db.JSON, nullable=False, default=dict)
    difficulty_distribution_json = db.Column(db.JSON, nullable=False, default=dict)

    total_questions = db.Column(db.Integer, nullable=False, default=0)
    duration_minutes = db.Column(db.Integer, nullable=False, default=30)
    marks_per_question = db.Column(db.Float, nullable=False, default=1.0)
    negative_marking = db.Column(db.Float, nullable=False, default=0.0)
    shuffle_questions = db.Column(db.Boolean, nullable=False, default=False)
    show_explanations_after_submit = db.Column(db.Boolean, nullable=False, default=True)

    starts_at = db.Column(db.DateTime, nullable=True)
    ends_at = db.Column(db.DateTime, nullable=True)
    is_available = db.Column(db.Boolean, nullable=False, default=True)
    status = db.Column(db.String(24), nullable=False, default="draft", index=True)

    source_document_id = db.Column(db.Integer, db.ForeignKey("aptitude_uploaded_documents.id", ondelete="SET NULL"), nullable=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    category = db.relationship("AptitudeCategory", lazy="joined")

    def to_dict(self):
        return {
            "id": self.id,
            "slug": self.slug,
            "title": self.title,
            "description": self.description,
            "test_type": self.test_type,
            "category_id": self.category_id,
            "category_name": self.category.name if self.category else None,
            "question_ids": self.question_ids_json or [],
            "category_distribution": self.category_distribution_json or {},
            "difficulty_distribution": self.difficulty_distribution_json or {},
            "total_questions": self.total_questions,
            "duration_minutes": self.duration_minutes,
            "marks_per_question": float(self.marks_per_question or 1.0),
            "negative_marking": float(self.negative_marking or 0.0),
            "shuffle_questions": self.shuffle_questions,
            "show_explanations_after_submit": self.show_explanations_after_submit,
            "starts_at": self.starts_at.isoformat() if self.starts_at else None,
            "ends_at": self.ends_at.isoformat() if self.ends_at else None,
            "is_available": self.is_available,
            "status": self.status,
            "source_document_id": self.source_document_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class AptitudeSession(db.Model):
    __tablename__ = "aptitude_sessions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    # topic_practice, timed_practice, sectional_test, mixed_practice, timed_mock, daily_challenge
    mode = db.Column(db.String(32), nullable=False, index=True)
    title = db.Column(db.String(180), nullable=False)

    category_id = db.Column(db.Integer, db.ForeignKey("aptitude_categories.id", ondelete="SET NULL"), nullable=True)
    topic_id = db.Column(db.Integer, db.ForeignKey("aptitude_topics.id", ondelete="SET NULL"), nullable=True)
    mock_test_id = db.Column(db.Integer, db.ForeignKey("aptitude_mock_tests.id", ondelete="SET NULL"), nullable=True, index=True)
    difficulty_filter = db.Column(db.String(20), nullable=False, default="mixed")
    config_json = db.Column(db.JSON, nullable=False, default=dict)

    question_ids_json = db.Column(db.JSON, nullable=False, default=list)
    question_snapshot_json = db.Column(db.JSON, nullable=True)
    answers_json = db.Column(db.JSON, nullable=False, default=dict)

    time_limit_seconds = db.Column(db.Integer, nullable=True)
    time_taken_seconds = db.Column(db.Integer, nullable=False, default=0)
    status = db.Column(db.String(24), nullable=False, default="in_progress", index=True)

    total_questions = db.Column(db.Integer, nullable=False, default=0)
    correct_count = db.Column(db.Integer, nullable=False, default=0)
    incorrect_count = db.Column(db.Integer, nullable=False, default=0)
    unattempted_count = db.Column(db.Integer, nullable=False, default=0)
    accuracy_pct = db.Column(db.Float, nullable=False, default=0.0)
    marks_scored = db.Column(db.Float, nullable=True)
    max_marks = db.Column(db.Float, nullable=True)
    points_awarded = db.Column(db.Integer, nullable=False, default=0)
    report_json = db.Column(db.JSON, nullable=False, default=dict)

    started_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    submitted_at = db.Column(db.DateTime, nullable=True)

    user = db.relationship("User")

    def to_dict(self):
        return {
            "id": self.id,
            "mode": self.mode,
            "title": self.title,
            "category_id": self.category_id,
            "topic_id": self.topic_id,
            "mock_test_id": self.mock_test_id,
            "difficulty_filter": self.difficulty_filter,
            "config": self.config_json or {},
            "time_limit_seconds": self.time_limit_seconds,
            "time_taken_seconds": self.time_taken_seconds,
            "status": self.status,
            "total_questions": self.total_questions,
            "correct_count": self.correct_count,
            "incorrect_count": self.incorrect_count,
            "unattempted_count": self.unattempted_count,
            "accuracy_pct": round(float(self.accuracy_pct or 0.0), 1),
            "marks_scored": round(float(self.marks_scored), 2) if self.marks_scored is not None else None,
            "max_marks": round(float(self.max_marks), 2) if self.max_marks is not None else None,
            "points_awarded": self.points_awarded,
            "report": self.report_json or {},
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "submitted_at": self.submitted_at.isoformat() if self.submitted_at else None,
        }


class AptitudeAttempt(db.Model):
    __tablename__ = "aptitude_attempts"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id = db.Column(db.Integer, db.ForeignKey("aptitude_questions.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_id = db.Column(db.Integer, db.ForeignKey("aptitude_topics.id", ondelete="CASCADE"), nullable=False, index=True)
    category_id = db.Column(db.Integer, db.ForeignKey("aptitude_categories.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id = db.Column(db.Integer, db.ForeignKey("aptitude_sessions.id", ondelete="SET NULL"), nullable=True, index=True)

    mode = db.Column(db.String(32), nullable=False, default="topic_practice")
    selected_option_index = db.Column(db.Integer, nullable=True)
    numerical_input = db.Column(db.String(64), nullable=True)
    is_correct = db.Column(db.Boolean, nullable=False, default=False)
    time_spent_seconds = db.Column(db.Integer, nullable=False, default=0)
    hint_used = db.Column(db.Boolean, nullable=False, default=False)
    points_awarded = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    question = db.relationship("AptitudeQuestion")
    topic = db.relationship("AptitudeTopic")


class AptitudeTopicProgress(db.Model):
    __tablename__ = "aptitude_topic_progress"
    __table_args__ = (db.UniqueConstraint("user_id", "topic_id", name="uq_user_aptitude_topic"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_id = db.Column(db.Integer, db.ForeignKey("aptitude_topics.id", ondelete="CASCADE"), nullable=False, index=True)

    concept_read = db.Column(db.Boolean, nullable=False, default=False)
    questions_attempted = db.Column(db.Integer, nullable=False, default=0)
    correct_count = db.Column(db.Integer, nullable=False, default=0)
    incorrect_count = db.Column(db.Integer, nullable=False, default=0)
    unique_attempted_ids_json = db.Column(db.JSON, nullable=False, default=list)
    unique_correct_ids_json = db.Column(db.JSON, nullable=False, default=list)
    accuracy_pct = db.Column(db.Float, nullable=False, default=0.0)
    total_time_seconds = db.Column(db.Integer, nullable=False, default=0)
    avg_time_seconds = db.Column(db.Float, nullable=False, default=0.0)
    difficulty_stats_json = db.Column(
        db.JSON,
        nullable=False,
        default=lambda: {
            "easy": {"attempted": 0, "correct": 0},
            "medium": {"attempted": 0, "correct": 0},
            "hard": {"attempted": 0, "correct": 0},
        },
    )
    status = db.Column(db.String(24), nullable=False, default="not_started")
    last_practiced_at = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    topic = db.relationship("AptitudeTopic")

    def to_dict(self):
        return {
            "topic_id": self.topic_id,
            "concept_read": self.concept_read,
            "questions_attempted": self.questions_attempted,
            "correct_count": self.correct_count,
            "incorrect_count": self.incorrect_count,
            "unique_attempted": len(self.unique_attempted_ids_json or []),
            "unique_correct": len(self.unique_correct_ids_json or []),
            "accuracy_pct": round(float(self.accuracy_pct or 0.0), 1),
            "avg_time_seconds": round(float(self.avg_time_seconds or 0.0), 1),
            "difficulty_stats": self.difficulty_stats_json or {},
            "status": self.status,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


class AptitudeDailyChallenge(db.Model):
    __tablename__ = "aptitude_daily_challenges"

    id = db.Column(db.Integer, primary_key=True)
    challenge_date = db.Column(db.Date, nullable=False, index=True)
    title = db.Column(db.String(160), nullable=False, default="Daily Aptitude Challenge", server_default="Daily Aptitude Challenge")
    question_ids_json = db.Column(db.JSON, nullable=False, default=list)
    bonus_points = db.Column(db.Integer, nullable=False, default=15)
    status = db.Column(db.String(24), nullable=False, default="published", server_default="published", index=True)
    allow_multiple_on_date = db.Column(db.Boolean, nullable=False, default=False)
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=True, default=utcnow, onupdate=utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "challenge_date": self.challenge_date.isoformat() if self.challenge_date else None,
            "title": self.title or "Daily Aptitude Challenge",
            "question_ids": self.question_ids_json or [],
            "question_count": len(self.question_ids_json or []),
            "bonus_points": self.bonus_points,
            "status": self.status or "published",
            "allow_multiple_on_date": self.allow_multiple_on_date,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class AdminAuditLog(db.Model):
    __tablename__ = "admin_audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    actor_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    actor_email = db.Column(db.String(255), nullable=False, default="")
    action = db.Column(db.String(120), nullable=False, index=True)
    target_type = db.Column(db.String(64), nullable=False, default="")
    target_id = db.Column(db.String(64), nullable=False, default="")
    summary = db.Column(db.String(255), nullable=False, default="")
    details_json = db.Column(db.JSON, nullable=False, default=dict)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    def to_dict(self):
        return {
            "id": self.id,
            "actor_id": self.actor_id,
            "actor_email": self.actor_email,
            "action": self.action,
            "target_type": self.target_type,
            "target_id": self.target_id,
            "summary": self.summary,
            "details": self.details_json or {},
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class AptitudeUserDaily(db.Model):
    __tablename__ = "aptitude_user_daily"
    __table_args__ = (db.UniqueConstraint("user_id", "daily_id", name="uq_user_aptitude_daily"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    daily_id = db.Column(db.Integer, db.ForeignKey("aptitude_daily_challenges.id", ondelete="CASCADE"), nullable=False, index=True)
    attempts_count = db.Column(db.Integer, nullable=False, default=0)
    best_score = db.Column(db.Integer, nullable=False, default=0)
    completed = db.Column(db.Boolean, nullable=False, default=False)
    points_awarded = db.Column(db.Integer, nullable=False, default=0)
    completed_at = db.Column(db.DateTime, nullable=True)


class AptitudeUserStats(db.Model):
    __tablename__ = "aptitude_user_stats"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    total_points = db.Column(db.Integer, nullable=False, default=0)
    current_streak = db.Column(db.Integer, nullable=False, default=0)
    best_streak = db.Column(db.Integer, nullable=False, default=0)
    last_practice_date = db.Column(db.Date, nullable=True)
    best_mock_accuracy = db.Column(db.Float, nullable=False, default=0.0)
    best_mock_score = db.Column(db.Integer, nullable=False, default=0)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class AptitudeAIConfig(db.Model):
    __tablename__ = "aptitude_ai_configs"

    id = db.Column(db.Integer, primary_key=True)
    config_slot = db.Column(db.String(32), nullable=False, unique=True, default="default")
    provider = db.Column(db.String(40), nullable=False, default="gemini")
    model_name = db.Column(db.String(120), nullable=False, default="gemini-2.0-flash")

    encrypted_api_key = db.Column(db.Text, nullable=False, default="")
    encryption_iv = db.Column(db.String(64), nullable=False, default="")
    encryption_version = db.Column(db.String(32), nullable=False, default="aes-256-gcm-v1")
    key_configured = db.Column(db.Boolean, nullable=False, default=False)
    credentials_removed = db.Column(db.Boolean, nullable=False, default=False)
    masked_key_label = db.Column(db.String(48), nullable=False, default="")

    enabled = db.Column(db.Boolean, nullable=False, default=False)
    rate_limit_per_min = db.Column(db.Integer, nullable=False, default=20)
    daily_limit = db.Column(db.Integer, nullable=False, default=50)
    max_tokens = db.Column(db.Integer, nullable=False, default=650)
    explanation_style = db.Column(db.String(32), nullable=False, default="step_by_step")
    hint_behavior = db.Column(db.String(32), nullable=False, default="nudge_only")
    features_json = db.Column(
        db.JSON,
        nullable=False,
        default=lambda: {
            "concept": True,
            "hint": True,
            "explain": True,
            "shortcut": True,
            "wrong_option": True,
            "similar": True,
        },
    )

    last_test_status = db.Column(db.String(24), nullable=False, default="untested")
    last_test_message = db.Column(db.String(255), nullable=False, default="")
    last_tested_at = db.Column(db.DateTime, nullable=True)
    updated_by_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    def to_safe_dict(self):
        return {
            "provider": self.provider or "gemini",
            "model": self.model_name or "gemini-2.0-flash",
            "enabled": bool(self.enabled),
            "api_key_configured": bool(self.key_configured and self.encrypted_api_key),
            "masked_key": self.masked_key_label if (self.key_configured and self.encrypted_api_key) else "",
            "credentials_removed": bool(self.credentials_removed),
            "encryption_version": self.encryption_version or "aes-256-gcm-v1",
            "rate_limit_per_min": int(self.rate_limit_per_min or 20),
            "daily_limit": int(self.daily_limit or 50),
            "max_tokens": int(self.max_tokens or 650),
            "explanation_style": self.explanation_style or "step_by_step",
            "hint_behavior": self.hint_behavior or "nudge_only",
            "features": dict(self.features_json or {}),
            "last_test_status": self.last_test_status or "untested",
            "last_test_message": self.last_test_message or "",
            "last_tested_at": self.last_tested_at.isoformat() if self.last_tested_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
