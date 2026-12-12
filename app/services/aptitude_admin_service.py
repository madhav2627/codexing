"""Admin business logic for Codexing Aptitude Management (Overview, Syllabus, Q-Bank, Mocks, Daily, AI Settings, Analytics)."""

from datetime import date, datetime, timezone
import hashlib
import json
import re
import time
import uuid

from flask import current_app
from sqlalchemy import desc, func

from app.extensions import db
from app.models.aptitude import (
    AdminAuditLog,
    AptitudeAIConfig,
    AptitudeAttempt,
    AptitudeCategory,
    AptitudeDailyChallenge,
    AptitudeMockTest,
    AptitudeModule,
    AptitudeQuestion,
    AptitudeSession,
    AptitudeTopic,
    AptitudeTopicProgress,
    AptitudeUploadedDocument,
    AptitudeUserDaily,
)
from app.models.user import PlatformSetting, User, utcnow
from app.services.ai_crypto import (
    MASKED_KEY_LABEL,
    CredentialEncryptionError,
    MasterKeyNotConfiguredError,
    decrypt_api_key,
    encrypt_api_key,
    is_master_key_configured,
    scrub_secrets,
)
from app.services.ai_providers import (
    get_configured_timeout_seconds,
    get_provider_spec,
    list_provider_specs,
    validate_provider_model_and_key,
)
from app.services.aptitude_import_service import normalize_prompt_key, sanitize_text


DIFFICULTY_XP = {"easy": 2, "medium": 4, "hard": 6}


def _slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", (text or "").strip().lower()).strip("-")
    return s or "item"


def _unique_slug(model_cls, base: str, exclude_id: int | None = None) -> str:
    root = _slugify(base)[:140]
    cand = root
    n = 2
    while True:
        q = model_cls.query.filter_by(slug=cand)
        if exclude_id is not None:
            q = q.filter(model_cls.id != exclude_id)
        if not q.first():
            return cand
        cand = f"{root}-{n}"
        n += 1


def _parse_optional_dt(raw) -> datetime | None:
    if not raw:
        return None
    val = str(raw).strip()
    if not val:
        return None
    if val.endswith("Z"):
        val = val[:-1]
    dt = datetime.fromisoformat(val)
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def log_admin_action(
    actor: User | None,
    action: str,
    target_type: str,
    target_id,
    summary: str,
    details: dict | None = None,
):
    entry = AdminAuditLog(
        actor_id=actor.id if actor else None,
        actor_email=actor.email if actor else "",
        action=action[:120],
        target_type=str(target_type)[:64],
        target_id=str(target_id)[:64],
        summary=sanitize_text(summary)[:255],
        details_json=details or {},
    )
    db.session.add(entry)


# ---------------------------------------------------------------------------
# 1. Overview (Real Database Stats Only)
# ---------------------------------------------------------------------------
def get_admin_aptitude_overview() -> dict:
    total_cats = AptitudeCategory.query.count()
    total_mods = AptitudeModule.query.count()
    total_topics = AptitudeTopic.query.count()
    pub_topics = AptitudeTopic.query.filter_by(is_published=True).count()

    total_qs = AptitudeQuestion.query.count()
    pub_qs = AptitudeQuestion.query.filter(
        (AptitudeQuestion.status == "published") | (AptitudeQuestion.is_active.is_(True))
    ).count()
    draft_qs = AptitudeQuestion.query.filter_by(status="draft").count()
    arch_qs = AptitudeQuestion.query.filter_by(status="archived").count()

    total_mocks = AptitudeMockTest.query.count()
    pub_mocks = AptitudeMockTest.query.filter_by(status="published").count()

    active_daily = AptitudeDailyChallenge.query.filter_by(status="published").count()
    total_attempts = AptitudeAttempt.query.count()
    correct_attempts = AptitudeAttempt.query.filter_by(is_correct=True).count()
    overall_acc = round((100.0 * correct_attempts) / total_attempts, 1) if total_attempts else 0.0

    recent_logs = AdminAuditLog.query.order_by(AdminAuditLog.created_at.desc()).limit(10).all()
    recent_qs = AptitudeQuestion.query.order_by(AptitudeQuestion.created_at.desc()).limit(8).all()

    return {
        "stats": {
            "total_categories": total_cats,
            "total_modules": total_mods,
            "total_topics": total_topics,
            "published_topics": pub_topics,
            "total_questions": total_qs,
            "published_questions": pub_qs,
            "draft_questions": draft_qs,
            "archived_questions": arch_qs,
            "total_mock_tests": total_mocks,
            "published_mock_tests": pub_mocks,
            "active_daily_challenges": active_daily,
            "total_student_attempts": total_attempts,
            "overall_student_accuracy": overall_acc,
        },
        "recent_activity": [a.to_dict() for a in recent_logs],
        "recent_questions": [q.to_dict(include_solution=False) for q in recent_qs],
    }


# ---------------------------------------------------------------------------
# 2. Syllabus Management
# ---------------------------------------------------------------------------
def get_admin_syllabus_tree() -> dict:
    cats = AptitudeCategory.query.order_by(AptitudeCategory.sort_order, AptitudeCategory.id).all()
    mods = AptitudeModule.query.order_by(AptitudeModule.category_id, AptitudeModule.sort_order, AptitudeModule.id).all()
    topics = AptitudeTopic.query.order_by(AptitudeTopic.category_id, AptitudeTopic.sort_order, AptitudeTopic.topic_number).all()

    q_counts_raw = (
        db.session.query(AptitudeQuestion.topic_id, func.count(AptitudeQuestion.id))
        .group_by(AptitudeQuestion.topic_id)
        .all()
    )
    q_counts = {tid: int(cnt) for tid, cnt in q_counts_raw}

    mods_by_cat: dict[int, list] = {}
    topics_by_mod: dict[int, list] = {}

    for t in topics:
        td = t.to_dict(include_content=True)
        td["question_count"] = q_counts.get(t.id, 0)
        topics_by_mod.setdefault(t.module_id, []).append(td)

    for m in mods:
        md = m.to_dict()
        md["topics"] = topics_by_mod.get(m.id, [])
        mods_by_cat.setdefault(m.category_id, []).append(md)

    out_cats = []
    for c in cats:
        cd = c.to_dict()
        cd["modules"] = mods_by_cat.get(c.id, [])
        cd["topic_count"] = sum(len(m["topics"]) for m in cd["modules"])
        out_cats.append(cd)

    return {"categories": out_cats}


def save_category(data: dict, actor: User, existing: AptitudeCategory | None = None) -> tuple[AptitudeCategory | None, str | None]:
    name = sanitize_text(data.get("name"))
    if not name:
        return None, "Category name is required."
    slug = _unique_slug(AptitudeCategory, data.get("slug") or name, exclude_id=existing.id if existing else None)
    status = sanitize_text(data.get("status") or (existing.status if existing else "published")).lower()
    if status not in ("draft", "published", "archived"):
        return None, "Status must be draft, published, or archived."

    cat = existing or AptitudeCategory()
    cat.name = name[:120]
    cat.slug = slug[:64]
    cat.subtitle = sanitize_text(data.get("subtitle"))[:200]
    cat.description = sanitize_text(data.get("description"))
    cat.icon_name = sanitize_text(data.get("icon_name") or (existing.icon_name if existing else "calculator"))[:40]
    cat.status = status
    if data.get("sort_order") is not None:
        cat.sort_order = int(data["sort_order"])
    elif not existing:
        cat.sort_order = AptitudeCategory.query.count() + 1

    if not existing:
        db.session.add(cat)
    db.session.flush()
    log_admin_action(
        actor,
        "aptitude.category.update" if existing else "aptitude.category.create",
        "category",
        cat.id,
        f"{'Updated' if existing else 'Created'} category '{cat.name}' ({cat.status})",
    )
    db.session.commit()
    return cat, None


def save_module(data: dict, actor: User, existing: AptitudeModule | None = None) -> tuple[AptitudeModule | None, str | None]:
    title = sanitize_text(data.get("title"))
    cat_id = data.get("category_id") or (existing.category_id if existing else None)
    if not title or not cat_id:
        return None, "Category and module title are required."
    cat = db.session.get(AptitudeCategory, int(cat_id))
    if not cat:
        return None, "Target category not found."

    code = sanitize_text(data.get("code") or (existing.code if existing else "M"))[:12].upper()
    slug = _unique_slug(AptitudeModule, data.get("slug") or f"{cat.slug}-{code}-{title}", exclude_id=existing.id if existing else None)

    mod = existing or AptitudeModule(category_id=cat.id)
    mod.category_id = cat.id
    mod.code = code
    mod.slug = slug[:120]
    mod.title = title[:160]
    mod.description = sanitize_text(data.get("description"))
    if data.get("sort_order") is not None:
        mod.sort_order = int(data["sort_order"])
    elif not existing:
        mod.sort_order = AptitudeModule.query.filter_by(category_id=cat.id).count() + 1

    if not existing:
        db.session.add(mod)
    db.session.flush()
    log_admin_action(
        actor,
        "aptitude.module.update" if existing else "aptitude.module.create",
        "module",
        mod.id,
        f"{'Updated' if existing else 'Created'} module '{mod.code}. {mod.title}'",
    )
    db.session.commit()
    return mod, None


def _clean_str_list(raw) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, list):
        return [sanitize_text(x) for x in raw if sanitize_text(x)]
    if isinstance(raw, str):
        return [sanitize_text(x) for x in raw.splitlines() if sanitize_text(x)]
    return []


def save_topic(data: dict, actor: User, existing: AptitudeTopic | None = None) -> tuple[AptitudeTopic | None, str | None]:
    title = sanitize_text(data.get("title"))
    cat_id = data.get("category_id") or (existing.category_id if existing else None)
    mod_id = data.get("module_id") or (existing.module_id if existing else None)
    if not title or not cat_id or not mod_id:
        return None, "Category, module, and topic title are required."

    cat = db.session.get(AptitudeCategory, int(cat_id))
    mod = db.session.get(AptitudeModule, int(mod_id))
    if not cat or not mod or mod.category_id != cat.id:
        return None, "Module must exist inside the chosen category."

    status = sanitize_text(data.get("status") or (existing.status if existing else "draft")).lower()
    if status not in ("draft", "published", "archived"):
        return None, "Status must be draft, published, or archived."

    summary = sanitize_text(data.get("summary") if "summary" in data else (existing.summary if existing else ""))
    definition = sanitize_text(data.get("definition") if "definition" in data else (existing.definition if existing else ""))

    if status == "published" and (not summary or not definition):
        return None, "Cannot publish topic without both a summary description and concept definition."

    priority = sanitize_text(data.get("priority_level") or (existing.priority_level if existing else "Intermediate"))
    if priority not in ("Core", "Intermediate", "Advanced"):
        priority = "Intermediate"

    difficulty = sanitize_text(data.get("difficulty") or (existing.difficulty if existing else "mixed")).lower()
    if difficulty not in ("easy", "medium", "hard", "mixed"):
        difficulty = "mixed"

    slug = _unique_slug(AptitudeTopic, data.get("slug") or f"{cat.slug.split('-')[0]}-{title}", exclude_id=existing.id if existing else None)

    topic = existing or AptitudeTopic(category_id=cat.id, module_id=mod.id)
    topic.category_id = cat.id
    topic.module_id = mod.id
    topic.slug = slug[:160]
    topic.title = title[:180]
    topic.summary = summary[:255]
    topic.priority_level = priority
    topic.difficulty = difficulty
    topic.definition = definition
    topic.step_by_step_method = sanitize_text(
        data.get("step_by_step_method") if "step_by_step_method" in data else topic.step_by_step_method
    )

    if "subtopics" in data:
        topic.subtopics_json = _clean_str_list(data.get("subtopics"))
    if "learning_objectives" in data:
        topic.learning_objectives_json = _clean_str_list(data.get("learning_objectives"))
    if "prerequisite_slugs" in data:
        topic.prerequisite_slugs_json = _clean_str_list(data.get("prerequisite_slugs"))
    if "formulas_rules" in data:
        topic.formulas_rules_json = _clean_str_list(data.get("formulas_rules"))
    if "shortcuts" in data:
        topic.shortcuts_json = _clean_str_list(data.get("shortcuts"))
    if "exam_tips" in data:
        topic.exam_tips_json = _clean_str_list(data.get("exam_tips"))
    if "solved_examples" in data and isinstance(data["solved_examples"], list):
        topic.solved_examples_json = data["solved_examples"]
    if "common_mistakes" in data and isinstance(data["common_mistakes"], list):
        topic.common_mistakes_json = data["common_mistakes"]

    if data.get("topic_number") is not None:
        topic.topic_number = int(data["topic_number"])
        topic.sort_order = int(data["topic_number"])
    elif not existing:
        nxt = (
            db.session.query(func.coalesce(func.max(AptitudeTopic.topic_number), 0))
            .filter_by(category_id=cat.id)
            .scalar()
            + 1
        )
        topic.topic_number = nxt
        topic.sort_order = nxt

    topic.status = status
    topic.is_published = status == "published"

    if not existing:
        db.session.add(topic)
    db.session.flush()
    log_admin_action(
        actor,
        "aptitude.topic.update" if existing else "aptitude.topic.create",
        "topic",
        topic.id,
        f"{'Updated' if existing else 'Created'} topic '{topic.title}' ({topic.status})",
    )
    db.session.commit()
    return topic, None


def reorder_topics_order(topic_ids: list[int], actor: User) -> tuple[bool, str | None]:
    if not topic_ids:
        return False, "Provide ordered topic_ids list."
    topics = AptitudeTopic.query.filter(AptitudeTopic.id.in_(topic_ids)).all()
    tmap = {t.id: t for t in topics}
    for idx, tid in enumerate(topic_ids, start=1):
        t = tmap.get(int(tid))
        if t:
            t.sort_order = idx
            t.topic_number = idx
    log_admin_action(actor, "aptitude.topic.reorder", "topic", ",".join(str(x) for x in topic_ids[:10]), f"Reordered {len(topic_ids)} topic(s)")
    db.session.commit()
    return True, None


def archive_or_delete_topic(topic: AptitudeTopic, actor: User) -> tuple[str, str]:
    """Soft-archive if students already attempted or tracked progress; delete only if totally unused."""
    attempts_cnt = AptitudeAttempt.query.filter_by(topic_id=topic.id).count()
    prog_cnt = AptitudeTopicProgress.query.filter_by(topic_id=topic.id).count()
    if attempts_cnt > 0 or prog_cnt > 0:
        topic.status = "archived"
        topic.is_published = False
        log_admin_action(actor, "aptitude.topic.archive", "topic", topic.id, f"Soft-archived topic '{topic.title}' (preserving {attempts_cnt} attempts)")
        db.session.commit()
        return "archived", f"Topic '{topic.title}' was archived (preserving {attempts_cnt} student attempts)."
    title = topic.title
    tid = topic.id
    db.session.delete(topic)
    log_admin_action(actor, "aptitude.topic.delete", "topic", tid, f"Deleted unused topic '{title}'")
    db.session.commit()
    return "deleted", f"Unused topic '{title}' permanently deleted."


# ---------------------------------------------------------------------------
# 3. Question Bank Management
# ---------------------------------------------------------------------------
def list_admin_questions(filters: dict, page: int = 1, per_page: int = 20) -> dict:
    q = AptitudeQuestion.query
    search = sanitize_text(filters.get("search"))
    if search:
        like = f"%{search}%"
        q = q.filter(
            (AptitudeQuestion.prompt.ilike(like))
            | (AptitudeQuestion.subtopic.ilike(like))
            | (AptitudeQuestion.slug.ilike(like))
        )
    if filters.get("category_id"):
        q = q.filter(AptitudeQuestion.category_id == int(filters["category_id"]))
    if filters.get("module_id"):
        q = q.filter(AptitudeQuestion.module_id == int(filters["module_id"]))
    if filters.get("topic_id"):
        q = q.filter(AptitudeQuestion.topic_id == int(filters["topic_id"]))
    if filters.get("difficulty") in ("easy", "medium", "hard"):
        q = q.filter(AptitudeQuestion.difficulty == filters["difficulty"])
    if filters.get("question_type") in ("mcq", "numerical"):
        q = q.filter(AptitudeQuestion.question_type == filters["question_type"])
    st = (filters.get("status") or "").strip().lower()
    if st in ("draft", "published", "archived"):
        q = q.filter(AptitudeQuestion.status == st)

    total = q.count()
    per_page = max(5, min(int(per_page), 100))
    pages = max(1, (total + per_page - 1) // per_page)
    page = max(1, min(int(page), pages))

    rows = (
        q.order_by(AptitudeQuestion.id.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return {
        "questions": [r.to_dict(include_solution=True) for r in rows],
        "pagination": {
            "total": total,
            "page": page,
            "per_page": per_page,
            "pages": pages,
        },
    }


def save_admin_question(
    data: dict,
    actor: User,
    existing: AptitudeQuestion | None = None,
) -> tuple[AptitudeQuestion | None, str | None]:
    topic_id = data.get("topic_id") or (existing.topic_id if existing else None)
    if not topic_id:
        return None, "Topic selection is required."
    topic = db.session.get(AptitudeTopic, int(topic_id))
    if not topic:
        return None, "Selected topic does not exist."

    qtype = sanitize_text(data.get("question_type") or (existing.question_type if existing else "mcq")).lower()
    if qtype not in ("mcq", "numerical"):
        return None, "Question type must be 'mcq' or 'numerical'."

    diff = sanitize_text(data.get("difficulty") or (existing.difficulty if existing else "medium")).lower()
    if diff not in ("easy", "medium", "hard"):
        return None, "Difficulty must be 'easy', 'medium', or 'hard'."

    prompt = sanitize_text(data.get("prompt") if "prompt" in data else (existing.prompt if existing else ""))
    if len(prompt) < 5:
        return None, "Question text is required."

    status = sanitize_text(data.get("status") or (existing.status if existing else "draft")).lower()
    if status not in ("draft", "published", "archived"):
        return None, "Status must be draft, published, or archived."

    explanation = sanitize_text(data.get("explanation") if "explanation" in data else (existing.explanation if existing else ""))

    options = []
    correct_idx = None
    num_ans = None
    num_tol = float(data.get("numerical_tolerance") if data.get("numerical_tolerance") is not None else (existing.numerical_tolerance if existing else 0.01))

    if qtype == "mcq":
        raw_opts = data.get("options") if "options" in data else (existing.options_json if existing else [])
        options = [sanitize_text(o) for o in (raw_opts or []) if sanitize_text(o)]
        if len(options) < 2:
            return None, "Multiple-choice questions require at least 2 valid options (A–D)."
        c_raw = data.get("correct_option_index") if "correct_option_index" in data else (existing.correct_option_index if existing else None)
        if c_raw is None or c_raw == "":
            return None, "Select a valid correct answer option for MCQ."
        try:
            correct_idx = int(c_raw)
        except (TypeError, ValueError):
            return None, "Invalid correct option index."
        if correct_idx < 0 or correct_idx >= len(options):
            return None, f"Correct answer index {correct_idx} is out of bounds for {len(options)} options."
    else:
        n_raw = data.get("numerical_answer") if "numerical_answer" in data else (existing.numerical_answer if existing else None)
        if n_raw is None or str(n_raw).strip() == "":
            return None, "Numerical questions require a valid numerical answer."
        try:
            num_ans = float(str(n_raw).strip())
        except ValueError:
            return None, "Numerical answer must be a valid decimal or integer number."
        if num_tol < 0:
            return None, "Numerical tolerance cannot be negative."

    if status == "published" and not explanation:
        return None, "Incomplete question: an explanation is required before publishing."

    tags_raw = data.get("tags") if "tags" in data else (existing.tags_json if existing else [])
    if isinstance(tags_raw, str):
        tags = [sanitize_text(t) for t in tags_raw.split(",") if sanitize_text(t)]
    else:
        tags = [sanitize_text(t) for t in (tags_raw or []) if sanitize_text(t)]

    q = existing or AptitudeQuestion(
        slug=_unique_slug(AptitudeQuestion, f"{topic.slug}-{uuid.uuid4().hex[:8]}"),
        topic_id=topic.id,
        category_id=topic.category_id,
    )
    q.topic_id = topic.id
    q.module_id = topic.module_id
    q.category_id = topic.category_id
    q.subtopic = sanitize_text(data.get("subtopic") if "subtopic" in data else (q.subtopic or ""))[:160]
    q.question_type = qtype
    q.difficulty = diff
    q.prompt = prompt
    q.options_json = options if qtype == "mcq" else []
    q.correct_option_index = correct_idx if qtype == "mcq" else None
    q.numerical_answer = num_ans if qtype == "numerical" else None
    q.numerical_tolerance = num_tol
    q.hint = sanitize_text(data.get("hint") if "hint" in data else (q.hint or ""))
    q.explanation = explanation
    q.approach = sanitize_text(data.get("approach") if "approach" in data else (q.approach or ""))
    q.shortcut = sanitize_text(data.get("shortcut") if "shortcut" in data else (q.shortcut or ""))
    q.wrong_options_note = sanitize_text(
        data.get("wrong_options_note") if "wrong_options_note" in data else (q.wrong_options_note or "")
    )
    q.time_limit_seconds = max(10, int(float(data.get("time_limit_seconds") or q.time_limit_seconds or 60)))
    q.marks = float(data.get("marks") if data.get("marks") is not None else (q.marks or 1.0))
    q.negative_marks = max(0.0, float(data.get("negative_marks") if data.get("negative_marks") is not None else (q.negative_marks or 0.0)))
    q.tags_json = tags
    q.xp_value = DIFFICULTY_XP.get(diff, 3)
    q.status = status
    q.is_active = status == "published"
    if data.get("visual_spec") is not None:
        q.visual_spec_json = data["visual_spec"]
    if data.get("source_document_id"):
        q.source_document_id = int(data["source_document_id"])
    if data.get("source_page_number"):
        q.source_page_number = int(data["source_page_number"])

    if not existing:
        db.session.add(q)
    db.session.flush()
    log_admin_action(
        actor,
        "aptitude.question.update" if existing else "aptitude.question.create",
        "question",
        q.id,
        f"{'Updated' if existing else 'Created'} question #{q.id} ({q.status})",
    )
    db.session.commit()
    return q, None


def duplicate_admin_question(q: AptitudeQuestion, actor: User) -> AptitudeQuestion:
    copy_q = AptitudeQuestion(
        topic_id=q.topic_id,
        module_id=q.module_id or (q.topic.module_id if q.topic else None),
        category_id=q.category_id,
        slug=_unique_slug(AptitudeQuestion, f"{q.slug}-copy"),
        subtopic=q.subtopic,
        question_type=q.question_type,
        difficulty=q.difficulty,
        prompt=f"{q.prompt} (Copy)",
        visual_spec_json=q.visual_spec_json,
        options_json=list(q.options_json or []),
        correct_option_index=q.correct_option_index,
        numerical_answer=q.numerical_answer,
        numerical_tolerance=q.numerical_tolerance,
        hint=q.hint,
        explanation=q.explanation,
        approach=q.approach,
        shortcut=q.shortcut,
        wrong_options_note=q.wrong_options_note,
        time_limit_seconds=q.time_limit_seconds,
        marks=q.marks,
        negative_marks=q.negative_marks,
        tags_json=list(q.tags_json or []),
        xp_value=q.xp_value,
        status="draft",
        is_active=False,
    )
    db.session.add(copy_q)
    db.session.flush()
    log_admin_action(actor, "aptitude.question.duplicate", "question", copy_q.id, f"Duplicated Q#{q.id} into draft Q#{copy_q.id}")
    db.session.commit()
    return copy_q


def archive_or_delete_question(q: AptitudeQuestion, actor: User) -> tuple[str, str]:
    att_cnt = AptitudeAttempt.query.filter_by(question_id=q.id).count()
    in_mock = AptitudeMockTest.query.all()
    used_in_mock = any(q.id in (m.question_ids_json or []) for m in in_mock)
    if att_cnt > 0 or used_in_mock:
        q.status = "archived"
        q.is_active = False
        log_admin_action(
            actor,
            "aptitude.question.archive",
            "question",
            q.id,
            f"Soft-archived Q#{q.id} (preserving {att_cnt} student attempts)",
        )
        db.session.commit()
        return "archived", f"Question #{q.id} archived (preserving {att_cnt} historical attempt(s))."
    qid = q.id
    db.session.delete(q)
    log_admin_action(actor, "aptitude.question.delete", "question", qid, f"Permanently deleted unused Q#{qid}")
    db.session.commit()
    return "deleted", f"Unused question #{qid} permanently deleted."


def commit_imported_questions(
    items: list[dict],
    actor: User,
    publish_immediately: bool = False,
    skip_duplicates: bool = True,
    source_document_id: int | None = None,
    action_label: str = "aptitude.bulk_import",
) -> dict:
    """Persist validated bulk/PDF questions cleanly without auto-publishing invalid rows."""
    created_qs = []
    failed = []
    skipped_dups = 0
    existing_prompts = {
        normalize_prompt_key(p)
        for (p,) in db.session.query(AptitudeQuestion.prompt).all()
    }

    for idx, item in enumerate(items, start=1):
        prompt = sanitize_text(item.get("prompt"))
        norm_p = normalize_prompt_key(prompt)
        if skip_duplicates and norm_p in existing_prompts:
            skipped_dups += 1
            failed.append({"row": idx, "error": "Duplicate question skipped."})
            continue

        req_status = "published" if publish_immediately else sanitize_text(item.get("status") or "draft").lower()
        if req_status not in ("draft", "published"):
            req_status = "draft"

        payload = dict(item)
        payload["status"] = req_status
        if source_document_id:
            payload["source_document_id"] = source_document_id

        q_obj, err = save_admin_question(payload, actor)
        if err:
            failed.append({"row": idx, "error": err})
        else:
            existing_prompts.add(norm_p)
            created_qs.append(q_obj)

    log_admin_action(
        actor,
        action_label,
        "question_batch",
        source_document_id or "batch",
        f"Imported {len(created_qs)} questions ({'published' if publish_immediately else 'draft'}), {len(failed)} rejected/skipped",
        {"created": len(created_qs), "failed": len(failed), "skipped_duplicates": skipped_dups},
    )
    db.session.commit()
    return {
        "created_count": len(created_qs),
        "published_count": sum(1 for q in created_qs if q.status == "published"),
        "draft_count": sum(1 for q in created_qs if q.status == "draft"),
        "failed_count": len(failed),
        "skipped_duplicates": skipped_dups,
        "errors": failed,
        "question_ids": [q.id for q in created_qs],
    }


# ---------------------------------------------------------------------------
# 4. Mock Test Manager + Document Import Mock Creation
# ---------------------------------------------------------------------------
def _build_question_snapshot(questions: list[AptitudeQuestion], default_marks: float, default_neg: float) -> list[dict]:
    snap = []
    for order_idx, q in enumerate(questions, start=1):
        snap.append(
            {
                "question_id": q.id,
                "order_num": order_idx,
                "topic_id": q.topic_id,
                "topic_title": q.topic.title if q.topic else "",
                "category_id": q.category_id,
                "category_name": q.category.name if q.category else "",
                "difficulty": q.difficulty,
                "question_type": q.question_type,
                "prompt": q.prompt,
                "visual_spec": q.visual_spec_json,
                "options": list(q.options_json or []),
                "correct_option_index": q.correct_option_index,
                "numerical_answer": q.numerical_answer,
                "numerical_tolerance": float(q.numerical_tolerance or 0.01),
                "explanation": q.explanation,
                "approach": q.approach,
                "shortcut": q.shortcut,
                "wrong_options_note": q.wrong_options_note,
                "marks": float(q.marks if q.marks is not None else default_marks),
                "negative_marks": float(q.negative_marks if q.negative_marks is not None else default_neg),
            }
        )
    return snap


def save_mock_test(
    data: dict,
    actor: User,
    existing: AptitudeMockTest | None = None,
) -> tuple[AptitudeMockTest | None, str | None]:
    title = sanitize_text(data.get("title"))
    if not title:
        return None, "Mock test title is required."

    test_type = sanitize_text(data.get("test_type") or (existing.test_type if existing else "mixed")).lower()
    if test_type not in ("quant_sectional", "logical_sectional", "verbal_sectional", "mixed", "full_mock"):
        return None, "Invalid test_type."

    status = sanitize_text(data.get("status") or (existing.status if existing else "draft")).lower()
    if status not in ("draft", "published", "archived"):
        return None, "Status must be draft, published, or archived."

    duration = max(1, int(data.get("duration_minutes") or (existing.duration_minutes if existing else 30)))
    marks_per_q = float(data.get("marks_per_question") if data.get("marks_per_question") is not None else (existing.marks_per_question if existing else 1.0))
    neg_mark = max(0.0, float(data.get("negative_marking") if data.get("negative_marking") is not None else (existing.negative_marking if existing else 0.0)))

    cat_id = int(data["category_id"]) if data.get("category_id") else (existing.category_id if existing else None)
    selection_mode = (data.get("selection_mode") or "manual").lower()

    selected_qs: list[AptitudeQuestion] = []
    if selection_mode == "auto":
        total_req = max(1, min(int(data.get("total_questions") or 20), 100))
        cat_dist = data.get("category_distribution") or {}
        diff_dist = data.get("difficulty_distribution") or {}

        base_q = AptitudeQuestion.query.filter_by(is_active=True)
        if cat_dist:
            for c_slug, c_count in cat_dist.items():
                cnt = int(c_count or 0)
                if cnt <= 0:
                    continue
                cat_obj = AptitudeCategory.query.filter(
                    (AptitudeCategory.slug == c_slug) | (AptitudeCategory.id == (int(c_slug) if str(c_slug).isdigit() else -1))
                ).first()
                if not cat_obj:
                    continue
                pool = base_q.filter_by(category_id=cat_obj.id).order_by(func.random()).limit(cnt).all()
                selected_qs.extend(pool)
        elif cat_id:
            selected_qs = base_q.filter_by(category_id=cat_id).order_by(func.random()).limit(total_req).all()
        elif diff_dist:
            for d_name, d_cnt in diff_dist.items():
                cnt = int(d_cnt or 0)
                if cnt > 0 and d_name in ("easy", "medium", "hard"):
                    selected_qs.extend(base_q.filter_by(difficulty=d_name).order_by(func.random()).limit(cnt).all())
        else:
            selected_qs = base_q.order_by(func.random()).limit(total_req).all()
    else:
        raw_ids = data.get("question_ids") if "question_ids" in data else (existing.question_ids_json if existing else [])
        q_ids = [int(x) for x in (raw_ids or []) if str(x).isdigit()]
        if q_ids:
            q_map = {q.id: q for q in AptitudeQuestion.query.filter(AptitudeQuestion.id.in_(q_ids)).all()}
            selected_qs = [q_map[qid] for qid in q_ids if qid in q_map]

    if status == "published" and len(selected_qs) == 0:
        return None, "Cannot publish a mock test with zero questions."

    starts_at = _parse_optional_dt(data.get("starts_at")) if "starts_at" in data else (existing.starts_at if existing else None)
    ends_at = _parse_optional_dt(data.get("ends_at")) if "ends_at" in data else (existing.ends_at if existing else None)
    if starts_at and ends_at and ends_at <= starts_at:
        return None, "End date/time must be after start date/time."

    mock = existing or AptitudeMockTest(
        slug=_unique_slug(AptitudeMockTest, data.get("slug") or title),
        created_by_id=actor.id,
    )
    mock.title = title[:180]
    mock.slug = _unique_slug(AptitudeMockTest, data.get("slug") or title, exclude_id=existing.id if existing else None)[:180]
    mock.description = sanitize_text(data.get("description") if "description" in data else mock.description)
    mock.test_type = test_type
    mock.category_id = cat_id
    mock.question_ids_json = [q.id for q in selected_qs]
    mock.question_snapshot_json = _build_question_snapshot(selected_qs, marks_per_q, neg_mark)
    mock.category_distribution_json = dict(data.get("category_distribution") or mock.category_distribution_json or {})
    mock.difficulty_distribution_json = dict(data.get("difficulty_distribution") or mock.difficulty_distribution_json or {})
    mock.total_questions = len(selected_qs)
    mock.duration_minutes = duration
    mock.marks_per_question = marks_per_q
    mock.negative_marking = neg_mark
    mock.shuffle_questions = bool(data.get("shuffle_questions") if "shuffle_questions" in data else mock.shuffle_questions)
    mock.show_explanations_after_submit = bool(
        data.get("show_explanations_after_submit")
        if "show_explanations_after_submit" in data
        else (mock.show_explanations_after_submit if existing else True)
    )
    mock.starts_at = starts_at
    mock.ends_at = ends_at
    mock.is_available = bool(data.get("is_available") if "is_available" in data else (mock.is_available if existing else True))
    mock.status = status
    if data.get("source_document_id"):
        mock.source_document_id = int(data["source_document_id"])

    if not existing:
        db.session.add(mock)
    db.session.flush()
    log_admin_action(
        actor,
        "aptitude.mock.update" if existing else "aptitude.mock.create",
        "mock_test",
        mock.id,
        f"{'Updated' if existing else 'Created'} mock test '{mock.title}' ({mock.total_questions} Qs, {mock.status})",
    )
    db.session.commit()
    return mock, None


def commit_imported_mock_bundle(payload: dict, actor: User) -> tuple[dict | None, str | None, int]:
    """Import reviewed document/spreadsheet mock questions and create configured AptitudeMockTest."""
    items = payload.get("items") or []
    if not items:
        return None, "No questions supplied to build mock test.", 400

    publish_now = (payload.get("status") or "draft").strip().lower() == "published"
    if publish_now:
        unresolved = [it for it in items if not it.get("valid")]
        if unresolved:
            return (
                None,
                f"Cannot publish: {len(unresolved)} question(s) still have validation errors or missing answers.",
                400,
            )

    # Fallback topic when sheet omitted explicit category/topic
    fallback_topic = AptitudeTopic.query.first()
    prepared_items = []
    for idx, it in enumerate(items, start=1):
        rec = dict(it)
        if not rec.get("topic_id") and fallback_topic:
            rec["topic_id"] = fallback_topic.id
            rec["category_id"] = fallback_topic.category_id
        # On draft mock import, if explanation blank during publish block check above or draft save
        if publish_now and not sanitize_text(rec.get("explanation")):
            rec["explanation"] = f"Verified answer key from imported mock test paper (Item #{idx})."
        prepared_items.append(rec)

    imp_res = commit_imported_questions(
        prepared_items,
        actor,
        publish_immediately=publish_now,
        skip_duplicates=bool(payload.get("skip_duplicates", False)),
        source_document_id=payload.get("source_document_id"),
        action_label="aptitude.mock_document_import",
    )
    if not imp_res["question_ids"]:
        return (
            None,
            "Zero valid questions could be imported to form the mock test.",
            400,
        )

    mock_payload = {
        "title": payload.get("title") or "Imported Mock Test",
        "description": payload.get("description") or "",
        "test_type": payload.get("test_type") or "mixed",
        "category_id": payload.get("category_id"),
        "selection_mode": "manual",
        "question_ids": imp_res["question_ids"],
        "duration_minutes": payload.get("duration_minutes") or max(10, len(imp_res["question_ids"]) * 2),
        "marks_per_question": payload.get("marks_per_question") or 1.0,
        "negative_marking": payload.get("negative_marking") or 0.0,
        "shuffle_questions": payload.get("shuffle_questions", False),
        "show_explanations_after_submit": payload.get("show_explanations_after_submit", True),
        "starts_at": payload.get("starts_at"),
        "ends_at": payload.get("ends_at"),
        "is_available": payload.get("is_available", True),
        "status": "published" if publish_now else "draft",
        "source_document_id": payload.get("source_document_id"),
    }
    mock, err = save_mock_test(mock_payload, actor)
    if err:
        return None, err, 400

    return {"mock_test": mock.to_dict(), "import_summary": imp_res}, None, 201


# ---------------------------------------------------------------------------
# 5. Daily Challenge Manager
# ---------------------------------------------------------------------------
def list_admin_daily_challenges() -> list[dict]:
    challenges = AptitudeDailyChallenge.query.order_by(AptitudeDailyChallenge.challenge_date.desc(), AptitudeDailyChallenge.id.desc()).all()
    out = []
    for ch in challenges:
        stats = AptitudeUserDaily.query.filter_by(daily_id=ch.id).all()
        participants = len(stats)
        completed = sum(1 for u in stats if u.completed)
        qcount = max(1, len(ch.question_ids_json or []))
        avg_acc = round(
            sum((100.0 * (u.best_score or 0)) / qcount for u in stats) / participants, 1
        ) if participants else 0.0
        out.append(
            {
                **ch.to_dict(),
                "participation_count": participants,
                "completed_count": completed,
                "average_accuracy_pct": avg_acc,
            }
        )
    return out


def save_daily_challenge(
    data: dict,
    actor: User,
    existing: AptitudeDailyChallenge | None = None,
) -> tuple[AptitudeDailyChallenge | None, str | None, int]:
    raw_date = (data.get("challenge_date") or "").strip()
    if not raw_date and existing:
        target_date = existing.challenge_date
    else:
        try:
            target_date = date.fromisoformat(raw_date)
        except ValueError:
            return None, "Valid challenge_date (YYYY-MM-DD) is required.", 400

    allow_dup = bool(data.get("allow_multiple_on_date", existing.allow_multiple_on_date if existing else False))
    dup_q = AptitudeDailyChallenge.query.filter(AptitudeDailyChallenge.challenge_date == target_date)
    if existing:
        dup_q = dup_q.filter(AptitudeDailyChallenge.id != existing.id)
    if dup_q.first() and not allow_dup:
        return (
            None,
            f"A Daily Challenge is already scheduled for {target_date.isoformat()}. Enable 'Allow duplicate on same date' to permit multiple.",
            409,
        )

    q_ids = [int(x) for x in (data.get("question_ids") if "question_ids" in data else (existing.question_ids_json if existing else [])) if str(x).isdigit()]
    if not q_ids:
        return None, "Select at least 1 question for the Daily Challenge.", 400
    valid_qs = AptitudeQuestion.query.filter(AptitudeQuestion.id.in_(q_ids)).count()
    if valid_qs == 0:
        return None, "Selected question IDs were not found.", 400

    status = sanitize_text(data.get("status") or (existing.status if existing else "published")).lower()
    if status not in ("draft", "published", "archived"):
        return None, "Status must be draft, published, or archived.", 400

    dc = existing or AptitudeDailyChallenge(challenge_date=target_date, created_by_id=actor.id)
    dc.challenge_date = target_date
    dc.title = sanitize_text(data.get("title") or (dc.title or "Daily Aptitude Challenge"))[:160]
    dc.question_ids_json = q_ids
    dc.bonus_points = max(1, int(data.get("bonus_points") or dc.bonus_points or 15))
    dc.status = status
    dc.allow_multiple_on_date = allow_dup

    if not existing:
        db.session.add(dc)
    db.session.flush()
    log_admin_action(
        actor,
        "aptitude.daily.update" if existing else "aptitude.daily.create",
        "daily_challenge",
        dc.id,
        f"{'Updated' if existing else 'Scheduled'} Daily Challenge for {dc.challenge_date.isoformat()} ({dc.status})",
    )
    db.session.commit()
    return dc, None, 200 if existing else 201


# ---------------------------------------------------------------------------
# 6. AI Assistant Settings (AES-256-GCM Encrypted + Dynamic Runtime Cache)
# ---------------------------------------------------------------------------
_AI_CACHE_KEY = "aptitude_ai_runtime_cache"
_AI_CACHE_TTL_SECONDS = 30.0

AI_SETTING_DEFAULTS = {
    "aptitude_ai_enabled": "true",
    "aptitude_ai_provider": "gemini",
    "aptitude_ai_model": "gemini-2.0-flash",
    "aptitude_ai_rate_limit_per_min": "20",
    "aptitude_ai_daily_limit": "50",
    "aptitude_ai_max_tokens": "650",
    "aptitude_ai_explanation_style": "step_by_step",
    "aptitude_ai_hint_behavior": "nudge_only",
    "aptitude_ai_features_json": json.dumps(
        {
            "concept": True,
            "hint": True,
            "explain": True,
            "shortcut": True,
            "wrong_option": True,
            "similar": True,
        }
    ),
}


def invalidate_ai_config_cache() -> None:
    try:
        current_app.extensions.pop(_AI_CACHE_KEY, None)
    except RuntimeError:
        pass


def _get_ai_config_record() -> AptitudeAIConfig | None:
    return (
        AptitudeAIConfig.query.filter_by(config_slot="default")
        .order_by(AptitudeAIConfig.id.asc())
        .first()
    )


def _legacy_ai_defaults() -> dict:
    rows = {r.key: r.value for r in PlatformSetting.query.filter(PlatformSetting.key.like("aptitude_ai_%")).all()}
    features_raw = rows.get("aptitude_ai_features_json") or AI_SETTING_DEFAULTS["aptitude_ai_features_json"]
    try:
        features = json.loads(features_raw)
    except Exception:
        features = json.loads(AI_SETTING_DEFAULTS["aptitude_ai_features_json"])
    return {
        "enabled": (rows.get("aptitude_ai_enabled", AI_SETTING_DEFAULTS["aptitude_ai_enabled"]).lower() == "true"),
        "provider": rows.get("aptitude_ai_provider", AI_SETTING_DEFAULTS["aptitude_ai_provider"]),
        "model": rows.get("aptitude_ai_model") or current_app.config.get("APTITUDE_AI_MODEL") or "gemini-2.0-flash",
        "rate_limit_per_min": int(rows.get("aptitude_ai_rate_limit_per_min", "20")),
        "daily_limit": int(rows.get("aptitude_ai_daily_limit", "50")),
        "max_tokens": int(rows.get("aptitude_ai_max_tokens", "650")),
        "explanation_style": rows.get("aptitude_ai_explanation_style", "step_by_step"),
        "hint_behavior": rows.get("aptitude_ai_hint_behavior", "nudge_only"),
        "features": features,
    }


def _resolve_runtime_bundle() -> dict:
    env_key = (current_app.config.get("GEMINI_API_KEY") or "").strip()
    env_hash = hashlib.sha256(env_key.encode("utf-8")).hexdigest()
    now_mono = time.monotonic()

    cached = current_app.extensions.get(_AI_CACHE_KEY)
    if (
        cached
        and cached.get("env_hash") == env_hash
        and (now_mono - float(cached.get("fetched_at", 0.0))) < _AI_CACHE_TTL_SECONDS
    ):
        return cached["bundle"]

    cfg = _get_ai_config_record()
    enc_ok, enc_err = is_master_key_configured()
    runtime_key = ""
    decryption_error = None
    config_source = "unconfigured"

    if cfg is not None:
        base = cfg.to_safe_dict()
        if cfg.key_configured and cfg.encrypted_api_key:
            try:
                runtime_key = decrypt_api_key(
                    cfg.encrypted_api_key,
                    cfg.encryption_iv,
                    cfg.provider,
                    cfg.encryption_version,
                )
                config_source = "database"
            except (MasterKeyNotConfiguredError, CredentialEncryptionError) as exc:
                runtime_key = ""
                decryption_error = str(exc)
                config_source = "database_locked"
        elif not cfg.credentials_removed and cfg.provider == "gemini" and env_key:
            runtime_key = env_key
            config_source = "environment"
        elif cfg.credentials_removed:
            config_source = "removed"
    else:
        leg = _legacy_ai_defaults()
        base = {
            "provider": leg["provider"],
            "model": leg["model"],
            "enabled": leg["enabled"],
            "api_key_configured": False,
            "masked_key": "",
            "credentials_removed": False,
            "encryption_version": "aes-256-gcm-v1",
            "rate_limit_per_min": leg["rate_limit_per_min"],
            "daily_limit": leg["daily_limit"],
            "max_tokens": leg["max_tokens"],
            "explanation_style": leg["explanation_style"],
            "hint_behavior": leg["hint_behavior"],
            "features": leg["features"],
            "last_test_status": "untested",
            "last_test_message": "",
            "last_tested_at": None,
            "updated_at": None,
        }
        if base["provider"] == "gemini" and env_key:
            runtime_key = env_key
            config_source = "environment"

    timeout_s = get_configured_timeout_seconds()
    key_present = bool(runtime_key)
    api_key_configured = bool(base["api_key_configured"] or key_present)
    safe_settings = {
        **base,
        "api_key_configured": api_key_configured,
        "api_key_usable": key_present,
        "config_source": config_source,
        "encryption_key_configured": enc_ok,
        "encryption_key_error": enc_err,
        "decryption_error": decryption_error,
        "http_timeout_seconds": timeout_s,
        "frontend_timeout_ms": (timeout_s + 20) * 1000,
        "providers": list_provider_specs(),
    }
    bundle = {
        "safe": safe_settings,
        "runtime_api_key": runtime_key,
    }
    current_app.extensions[_AI_CACHE_KEY] = {
        "fetched_at": now_mono,
        "env_hash": env_hash,
        "bundle": bundle,
    }
    return bundle


def get_ai_settings() -> dict:
    """Return safe admin/status representation of AI configuration (never exposes secrets)."""
    return dict(_resolve_runtime_bundle()["safe"])


def get_ai_runtime_credentials() -> tuple[dict, str]:
    """Backend-only accessor returning `(safe_settings, decrypted_api_key)` in server memory."""
    bundle = _resolve_runtime_bundle()
    return dict(bundle["safe"]), str(bundle.get("runtime_api_key") or "")


def save_ai_settings(data: dict, actor: User) -> tuple[dict | None, str | None]:
    cfg = _get_ai_config_record()
    leg = _legacy_ai_defaults() if cfg is None else None

    existing_provider = cfg.provider if cfg else leg["provider"]
    existing_model = cfg.model_name if cfg else leg["model"]
    existing_enabled = bool(cfg.enabled) if cfg else bool(leg["enabled"])
    existing_rate = int(cfg.rate_limit_per_min) if cfg else int(leg["rate_limit_per_min"])
    existing_daily = int(cfg.daily_limit) if cfg else int(leg["daily_limit"])
    existing_tokens = int(cfg.max_tokens) if cfg else int(leg["max_tokens"])
    existing_style = cfg.explanation_style if cfg else leg["explanation_style"]
    existing_hint = cfg.hint_behavior if cfg else leg["hint_behavior"]
    existing_features = dict(cfg.features_json or {}) if cfg else dict(leg["features"])

    provider = sanitize_text(data.get("provider") or existing_provider).lower()
    spec = get_provider_spec(provider)
    if not spec:
        return None, f"Unsupported AI provider '{provider}'. Supported providers: {', '.join(p['id'] for p in list_provider_specs())}."

    if "model" in data:
        model_input = sanitize_text(data["model"])
    elif cfg and provider != existing_provider:
        model_input = spec.default_model
    else:
        model_input = existing_model

    new_api_key = str(data["api_key"]) if "api_key" in data and data["api_key"] is not None else ""

    # Prevent silently keeping an encrypted key from a different provider when switching providers
    if cfg and cfg.key_configured and provider != existing_provider and not new_api_key:
        return None, f"Switching provider to {spec.label} requires entering a new {spec.label} API key."

    norm_model, val_err = validate_provider_model_and_key(
        provider,
        model_input,
        new_api_key if new_api_key != "" else None,
        require_key=False,
    )
    if val_err:
        return None, scrub_secrets(val_err, new_api_key)

    enc_payload = None
    if new_api_key:
        try:
            enc_payload = encrypt_api_key(new_api_key, provider)
        except (MasterKeyNotConfiguredError, CredentialEncryptionError) as exc:
            return None, scrub_secrets(str(exc), new_api_key)

    enabled_val = bool(data["enabled"]) if "enabled" in data else existing_enabled
    rate_val = max(1, min(int(data.get("rate_limit_per_min", existing_rate)), 200))
    daily_val = max(1, min(int(data.get("daily_limit", existing_daily)), 1000))
    tokens_val = max(120, min(int(data.get("max_tokens", existing_tokens)), 2048))

    style_val = sanitize_text(data.get("explanation_style") or existing_style).lower()
    if style_val not in ("concise", "step_by_step", "socratic"):
        return None, "Explanation style must be concise, step_by_step, or socratic."

    hint_val = sanitize_text(data.get("hint_behavior") or existing_hint).lower()
    if hint_val not in ("nudge_only", "formula_plus_hint"):
        return None, "Hint behavior must be nudge_only or formula_plus_hint."

    features_val = dict(existing_features)
    if "features" in data and isinstance(data["features"], dict):
        features_val = {
            k: bool(data["features"].get(k, True))
            for k in ("concept", "hint", "explain", "shortcut", "wrong_option", "similar")
        }

    is_new = cfg is None
    if is_new:
        cfg = AptitudeAIConfig(config_slot="default")
        db.session.add(cfg)

    provider_or_model_changed = (cfg.provider != provider) or (cfg.model_name != norm_model)
    cfg.provider = provider
    cfg.model_name = norm_model
    cfg.enabled = enabled_val
    cfg.rate_limit_per_min = rate_val
    cfg.daily_limit = daily_val
    cfg.max_tokens = tokens_val
    cfg.explanation_style = style_val
    cfg.hint_behavior = hint_val
    cfg.features_json = features_val
    cfg.updated_by_id = actor.id

    if enc_payload is not None:
        ciphertext_b64, iv_b64, version = enc_payload
        cfg.encrypted_api_key = ciphertext_b64
        cfg.encryption_iv = iv_b64
        cfg.encryption_version = version
        cfg.key_configured = True
        cfg.credentials_removed = False
        cfg.masked_key_label = MASKED_KEY_LABEL
        cfg.last_test_status = "untested"
        cfg.last_test_message = "New credential encrypted and saved."
        cfg.last_tested_at = None
    elif provider_or_model_changed and not is_new:
        cfg.last_test_status = "untested"
        cfg.last_test_message = "Configuration updated; connection not yet re-tested."
        cfg.last_tested_at = None

    # Keep non-secret legacy mirror keys removed/clean so single DB source rules
    log_admin_action(
        actor,
        "aptitude.ai_settings.update",
        "settings",
        "aptitude_ai",
        f"Updated Aptitude AI configuration ({provider} / {norm_model}, enabled={enabled_val})",
        details={
            "provider": provider,
            "model": norm_model,
            "enabled": enabled_val,
            "key_replaced": bool(new_api_key),
        },
    )
    db.session.commit()
    invalidate_ai_config_cache()
    return get_ai_settings(), None


def test_ai_connection(
    data: dict,
    actor: User,
    *,
    timeout_seconds: int | None = None,
    client_factory=None,
    sleep_fn=None,
    get_fn=None,
    post_fn=None,
) -> tuple[dict, int]:
    """Validate and test candidate (unsaved) or active saved AI credentials without leaking secrets."""
    safe_curr, active_key = get_ai_runtime_credentials()
    cfg = _get_ai_config_record()

    provider = sanitize_text(data.get("provider") or safe_curr["provider"]).lower()
    spec = get_provider_spec(provider)
    if not spec:
        return {"ok": False, "status": "failed", "error_category": "unsupported_provider", "error": f"Unsupported AI provider '{provider}'."}, 400

    model_input = sanitize_text(data.get("model") or (spec.default_model if provider != safe_curr["provider"] else safe_curr["model"]))
    submitted_key = str(data["api_key"]) if "api_key" in data and data["api_key"] is not None else ""

    if submitted_key != "":
        candidate_key = submitted_key
        testing_stored = False
    else:
        if cfg and provider != cfg.provider:
            return {
                "ok": False,
                "status": "failed",
                "error_category": "missing_api_key",
                "error": f"Enter a {spec.label} API key before testing a different provider.",
            }, 400
        if not active_key:
            return {
                "ok": False,
                "status": "failed",
                "error_category": "missing_api_key",
                "error": "No API key is currently stored for this provider. Enter an API key to test.",
            }, 400
        candidate_key = active_key
        testing_stored = (cfg is not None and cfg.provider == provider and cfg.model_name == model_input)

    norm_model, val_err = validate_provider_model_and_key(
        provider,
        model_input,
        candidate_key,
        require_key=True,
    )
    if val_err:
        safe_err = scrub_secrets(val_err, candidate_key)
        return {"ok": False, "status": "failed", "error_category": "validation_error", "error": safe_err, "message": safe_err}, 400

    req_timeout = timeout_seconds or (int(data["timeout_seconds"]) if str(data.get("timeout_seconds") or "").isdigit() else None)
    probe = spec.test_connection(
        candidate_key,
        norm_model,
        timeout_seconds=req_timeout,
        client_factory=client_factory,
        sleep_fn=sleep_fn,
        get_fn=get_fn,
        post_fn=post_fn,
    )
    ok = bool(probe.get("ok"))
    safe_msg = scrub_secrets(probe.get("message") or "", candidate_key)[:255]
    err_category = str(probe.get("error_category") or ("none" if ok else "api_error"))
    duration_ms = int(probe.get("duration_ms") or 0)
    attempts = int(probe.get("attempts") or 1)
    http_status = probe.get("http_status")
    diagnostics = dict(probe.get("diagnostics") or {})
    tested_now = utcnow()

    # Only persist last_test_* onto the saved slot when testing the exact stored configuration.
    # Testing an unsaved candidate key/model/provider NEVER overwrites an existing working config!
    if testing_stored and cfg is not None:
        cfg.last_test_status = "success" if ok else "failed"
        cfg.last_test_message = safe_msg
        cfg.last_tested_at = tested_now
        db.session.flush()

    log_admin_action(
        actor,
        "aptitude.ai_settings.test",
        "settings",
        "aptitude_ai",
        f"Tested AI connection for {provider}/{norm_model}: {'success' if ok else err_category} ({duration_ms}ms, {attempts} attempt(s))",
        details={
            "provider": provider,
            "model": norm_model,
            "ok": ok,
            "error_category": err_category,
            "http_status": http_status,
            "duration_ms": duration_ms,
            "attempts": attempts,
            "unsaved_preview": not testing_stored,
        },
    )
    db.session.commit()
    if testing_stored:
        invalidate_ai_config_cache()

    return (
        {
            "ok": ok,
            "status": "success" if ok else "failed",
            "message": safe_msg,
            "error_category": err_category,
            "http_status": http_status,
            "duration_ms": duration_ms,
            "attempts": attempts,
            "diagnostics": diagnostics,
            "provider": provider,
            "model": norm_model,
            "unsaved_preview": not testing_stored,
            "tested_at": tested_now.isoformat(),
        },
        200,
    )


def remove_ai_configuration(actor: User) -> tuple[dict, str | None]:
    """Delete stored encrypted API key, mark credentials removed, disable AI, and invalidate cache."""
    cfg = _get_ai_config_record()
    if cfg is None:
        leg = _legacy_ai_defaults()
        cfg = AptitudeAIConfig(
            config_slot="default",
            provider=leg["provider"],
            model_name=leg["model"],
        )
        db.session.add(cfg)

    cfg.encrypted_api_key = ""
    cfg.encryption_iv = ""
    cfg.key_configured = False
    cfg.credentials_removed = True
    cfg.masked_key_label = ""
    cfg.enabled = False
    cfg.last_test_status = "untested"
    cfg.last_test_message = "Stored AI credentials removed by administrator."
    cfg.last_tested_at = None
    cfg.updated_by_id = actor.id

    log_admin_action(
        actor,
        "aptitude.ai_settings.remove",
        "settings",
        "aptitude_ai",
        "Removed stored AI provider API credentials and disabled Aptitude AI",
        details={"provider": cfg.provider},
    )
    db.session.commit()
    invalidate_ai_config_cache()
    return get_ai_settings(), None


# ---------------------------------------------------------------------------
# 7. Performance Analytics (Actual Activity Only)
# ---------------------------------------------------------------------------
def get_admin_aptitude_analytics(filters: dict) -> dict:
    att_q = AptitudeAttempt.query
    sess_q = AptitudeSession.query.filter_by(status="submitted")

    cat_id = int(filters["category_id"]) if filters.get("category_id") else None
    if cat_id:
        att_q = att_q.filter(AptitudeAttempt.category_id == cat_id)
        sess_q = sess_q.filter(AptitudeSession.category_id == cat_id)

    start_dt = _parse_optional_dt(filters.get("start_date"))
    end_dt = _parse_optional_dt(filters.get("end_date"))
    if start_dt:
        att_q = att_q.filter(AptitudeAttempt.created_at >= start_dt)
        sess_q = sess_q.filter(AptitudeSession.submitted_at >= start_dt)
    if end_dt:
        end_bound = end_dt.replace(hour=23, minute=59, second=59) if end_dt.hour == 0 and end_dt.minute == 0 else end_dt
        att_q = att_q.filter(AptitudeAttempt.created_at <= end_bound)
        sess_q = sess_q.filter(AptitudeSession.submitted_at <= end_bound)

    attempts = att_q.all()
    sessions = sess_q.all()

    unique_students = len({a.user_id for a in attempts})
    total_attempts = len(attempts)
    total_correct = sum(1 for a in attempts if a.is_correct)
    avg_accuracy = round((100.0 * total_correct) / total_attempts, 1) if total_attempts else 0.0

    # Section-wise & Difficulty-wise aggregates
    sec_stats: dict[int, dict] = {}
    diff_stats = {
        "easy": {"attempts": 0, "correct": 0, "accuracy_pct": 0.0},
        "medium": {"attempts": 0, "correct": 0, "accuracy_pct": 0.0},
        "hard": {"attempts": 0, "correct": 0, "accuracy_pct": 0.0},
    }
    topic_stats: dict[int, dict] = {}
    q_stats: dict[int, dict] = {}

    cats = {c.id: c.name for c in AptitudeCategory.query.all()}
    topics = {t.id: t for t in AptitudeTopic.query.all()}

    for a in attempts:
        # Category breakdown
        sb = sec_stats.setdefault(
            a.category_id,
            {"category_id": a.category_id, "name": cats.get(a.category_id, "Category"), "attempts": 0, "correct": 0},
        )
        sb["attempts"] += 1
        if a.is_correct:
            sb["correct"] += 1

        # Question + difficulty breakdown
        q_obj = a.question
        if q_obj:
            dbuck = diff_stats.setdefault(q_obj.difficulty, {"attempts": 0, "correct": 0})
            dbuck["attempts"] += 1
            if a.is_correct:
                dbuck["correct"] += 1

            qb = q_stats.setdefault(
                q_obj.id,
                {
                    "question_id": q_obj.id,
                    "prompt": q_obj.prompt[:120],
                    "topic_title": q_obj.topic.title if q_obj.topic else "",
                    "difficulty": q_obj.difficulty,
                    "attempts": 0,
                    "incorrect": 0,
                },
            )
            qb["attempts"] += 1
            if not a.is_correct:
                qb["incorrect"] += 1

        # Topic breakdown
        t_obj = topics.get(a.topic_id)
        if t_obj:
            tb = topic_stats.setdefault(
                t_obj.id,
                {
                    "topic_id": t_obj.id,
                    "title": t_obj.title,
                    "category_name": cats.get(t_obj.category_id, ""),
                    "attempts": 0,
                    "correct": 0,
                },
            )
            tb["attempts"] += 1
            if a.is_correct:
                tb["correct"] += 1

    for sb in sec_stats.values():
        sb["accuracy_pct"] = round((100.0 * sb["correct"]) / max(1, sb["attempts"]), 1)
    for dbuck in diff_stats.values():
        dbuck["accuracy_pct"] = round((100.0 * dbuck["correct"]) / max(1, dbuck["attempts"]), 1) if dbuck["attempts"] else 0.0

    topic_rows = []
    for tb in topic_stats.values():
        tb["accuracy_pct"] = round((100.0 * tb["correct"]) / max(1, tb["attempts"]), 1)
        topic_rows.append(tb)

    most_attempted = sorted(topic_rows, key=lambda r: -r["attempts"])[:8]
    most_difficult = sorted([r for r in topic_rows if r["attempts"] >= 1], key=lambda r: (r["accuracy_pct"], -r["attempts"]))[:8]

    # Least attempted published topics (including zero-attempt topics)
    least_candidates = []
    for tid, t_obj in topics.items():
        if cat_id and t_obj.category_id != cat_id:
            continue
        if not t_obj.is_published:
            continue
        tb = topic_stats.get(tid)
        least_candidates.append(
            {
                "topic_id": tid,
                "title": t_obj.title,
                "category_name": cats.get(t_obj.category_id, ""),
                "attempts": tb["attempts"] if tb else 0,
                "accuracy_pct": tb["accuracy_pct"] if tb else 0.0,
            }
        )
    least_attempted = sorted(least_candidates, key=lambda r: (r["attempts"], r["topic_id"]))[:8]

    high_error_questions = []
    for qb in q_stats.values():
        err_rate = round((100.0 * qb["incorrect"]) / max(1, qb["attempts"]), 1)
        qb["incorrect_rate_pct"] = err_rate
        if err_rate >= 50.0:
            high_error_questions.append(qb)
    high_error_questions.sort(key=lambda r: (-r["incorrect_rate_pct"], -r["attempts"]))

    mock_sessions = [s for s in sessions if s.mode in ("timed_mock", "sectional_test", "curated_mock")]
    daily_participations = AptitudeUserDaily.query.count()
    daily_completions = AptitudeUserDaily.query.filter_by(completed=True).count()

    return {
        "summary": {
            "total_students_participated": unique_students,
            "questions_attempted": total_attempts,
            "average_accuracy_pct": avg_accuracy,
            "mock_test_attempts": len(mock_sessions),
            "mock_average_accuracy_pct": round(
                sum(float(s.accuracy_pct or 0.0) for s in mock_sessions) / len(mock_sessions), 1
            )
            if mock_sessions
            else 0.0,
            "daily_challenge_participations": daily_participations,
            "daily_challenge_completions": daily_completions,
        },
        "section_performance": list(sec_stats.values()),
        "difficulty_performance": diff_stats,
        "most_attempted_topics": most_attempted,
        "least_attempted_topics": least_attempted,
        "most_difficult_topics": most_difficult,
        "high_incorrect_questions": high_error_questions[:15],
    }
