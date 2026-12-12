"""Core domain services for Codexing Aptitude Arena."""

from datetime import date, datetime, timedelta, timezone
import random
import re

from sqlalchemy import desc, func

from app.extensions import db
from app.models.aptitude import (
    AptitudeAttempt,
    AptitudeCategory,
    AptitudeDailyChallenge,
    AptitudeMockTest,
    AptitudeModule,
    AptitudeQuestion,
    AptitudeSession,
    AptitudeTopic,
    AptitudeTopicProgress,
    AptitudeUserDaily,
    AptitudeUserStats,
)
from app.models.submission import Achievement, UserAchievement, XPTransaction
from app.models.user import User, utcnow
from app.seeds.aptitude.seed_aptitude import get_or_create_daily_aptitude_challenge
from app.services.achievement_service import evaluate_and_unlock_achievements
from app.services.xp_service import award_xp


def get_or_create_user_stats(user_id: int) -> AptitudeUserStats:
    stats = AptitudeUserStats.query.filter_by(user_id=user_id).first()
    if not stats:
        stats = AptitudeUserStats(user_id=user_id)
        db.session.add(stats)
        db.session.flush()
    return stats


def update_aptitude_streak(stats: AptitudeUserStats, practice_date: date | None = None) -> int:
    today = practice_date or datetime.now(timezone.utc).date()
    last = stats.last_practice_date
    if last == today:
        return int(stats.current_streak or 0)
    if last == today - timedelta(days=1):
        stats.current_streak = int(stats.current_streak or 0) + 1
    else:
        stats.current_streak = 1
    stats.last_practice_date = today
    if stats.current_streak > int(stats.best_streak or 0):
        stats.best_streak = stats.current_streak
    return int(stats.current_streak)


def _parse_numeric(raw_val) -> float | None:
    if raw_val is None:
        return None
    s = str(raw_val).strip()
    if not s:
        return None
    # Allow trailing %, Rs, $, commas, and simple fractions like 3/4
    cleaned = re.sub(r"[%,\s$]", "", s)
    if "/" in cleaned and cleaned.count("/") == 1:
        num, den = cleaned.split("/")
        try:
            den_f = float(den)
            if den_f == 0:
                return None
            return float(num) / den_f
        except ValueError:
            return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def check_question_answer(
    question: AptitudeQuestion,
    selected_option_index=None,
    numerical_input=None,
) -> tuple[bool, str | None]:
    """Validate and grade a single MCQ or numerical answer strictly server-side."""
    if question.question_type == "numerical":
        parsed = _parse_numeric(numerical_input)
        if parsed is None:
            return False, "invalid_number"
        if question.numerical_answer is None:
            return False, "missing_key"
        tol = max(1e-6, float(question.numerical_tolerance or 0.01))
        return abs(parsed - float(question.numerical_answer)) <= tol, None

    # Default: MCQ
    if selected_option_index is None or selected_option_index == "":
        return False, "unattempted"
    try:
        idx = int(selected_option_index)
    except (TypeError, ValueError):
        return False, "invalid_option"
    options = question.options_json or []
    if idx < 0 or idx >= len(options):
        return False, "out_of_range"
    return idx == int(question.correct_option_index), None


def _get_or_create_topic_progress(user_id: int, topic_id: int) -> AptitudeTopicProgress:
    prog = AptitudeTopicProgress.query.filter_by(user_id=user_id, topic_id=topic_id).first()
    if not prog:
        prog = AptitudeTopicProgress(
            user_id=user_id,
            topic_id=topic_id,
            difficulty_stats_json={
                "easy": {"attempted": 0, "correct": 0},
                "medium": {"attempted": 0, "correct": 0},
                "hard": {"attempted": 0, "correct": 0},
            },
        )
        db.session.add(prog)
        db.session.flush()
    return prog


def _apply_progress_update(
    user_id: int,
    question: AptitudeQuestion,
    is_correct: bool,
    time_spent_seconds: int = 0,
    total_topic_questions: int | None = None,
) -> AptitudeTopicProgress:
    prog = _get_or_create_topic_progress(user_id, question.topic_id)

    prog.questions_attempted = int(prog.questions_attempted or 0) + 1
    if is_correct:
        prog.correct_count = int(prog.correct_count or 0) + 1
    else:
        prog.incorrect_count = int(prog.incorrect_count or 0) + 1

    attempted_ids = list(prog.unique_attempted_ids_json or [])
    if question.id not in attempted_ids:
        attempted_ids.append(question.id)
    prog.unique_attempted_ids_json = attempted_ids

    correct_ids = list(prog.unique_correct_ids_json or [])
    if is_correct and question.id not in correct_ids:
        correct_ids.append(question.id)
    prog.unique_correct_ids_json = correct_ids

    safe_time = max(0, min(int(time_spent_seconds or 0), 3600))
    prog.total_time_seconds = int(prog.total_time_seconds or 0) + safe_time
    prog.avg_time_seconds = round(
        prog.total_time_seconds / max(1, prog.questions_attempted), 1
    )
    prog.accuracy_pct = round(
        (100.0 * prog.correct_count) / max(1, prog.questions_attempted), 1
    )

    diff_stats = {
        k: dict(v)
        for k, v in (
            prog.difficulty_stats_json
            or {
                "easy": {"attempted": 0, "correct": 0},
                "medium": {"attempted": 0, "correct": 0},
                "hard": {"attempted": 0, "correct": 0},
            }
        ).items()
    }
    bucket = diff_stats.setdefault(question.difficulty, {"attempted": 0, "correct": 0})
    bucket["attempted"] = int(bucket.get("attempted", 0)) + 1
    if is_correct:
        bucket["correct"] = int(bucket.get("correct", 0)) + 1
    prog.difficulty_stats_json = diff_stats

    if total_topic_questions is None:
        total_topic_questions = AptitudeQuestion.query.filter_by(
            topic_id=question.topic_id, is_active=True
        ).count()
    required_for_complete = max(1, min(total_topic_questions, 4))
    if len(correct_ids) >= total_topic_questions or (
        len(correct_ids) >= required_for_complete and prog.accuracy_pct >= 60.0
    ):
        prog.status = "completed"
        if not prog.completed_at:
            prog.completed_at = utcnow()
    else:
        prog.status = "in_progress"
    prog.last_practiced_at = utcnow()
    return prog


def mark_topic_concept_read(user_id: int, topic: AptitudeTopic) -> AptitudeTopicProgress:
    prog = _get_or_create_topic_progress(user_id, topic.id)
    prog.concept_read = True
    if prog.status == "not_started":
        prog.status = "in_progress"
    if not prog.last_practiced_at:
        prog.last_practiced_at = utcnow()
    db.session.commit()
    return prog


def _credit_question_xp(
    user: User, stats: AptitudeUserStats, question: AptitudeQuestion
) -> int:
    """Idempotently credit aptitude XP on first correct solve per question."""
    amount = int(question.xp_value or 3)
    awarded, _total = award_xp(
        user,
        amount,
        "aptitude_question",
        question.id,
        f"Aptitude solved: {question.topic.title if question.topic else question.slug}",
    )
    if awarded:
        stats.total_points = int(stats.total_points or 0) + amount
        return amount
    return 0


def build_question_hint(question: AptitudeQuestion) -> str:
    """Return a clean deterministic pre-submit hint without giving away the answer."""
    if question.hint and question.hint.strip():
        return question.hint.strip()
    if question.approach and question.approach.strip():
        return f"Approach tip: {question.approach.strip()}"
    topic = question.topic
    if topic and topic.shortcuts_json:
        return f"Recall shortcut: {topic.shortcuts_json[0]}"
    if topic and topic.formulas_rules_json:
        return f"Key rule: {topic.formulas_rules_json[0]}"
    return "Break the given values down step by step and eliminate impossible options first."


def submit_single_question_attempt(
    user: User,
    question: AptitudeQuestion,
    selected_option_index=None,
    numerical_input=None,
    time_spent_seconds: int = 0,
    hint_used: bool = False,
    mode: str = "topic_practice",
) -> tuple[dict | None, str | None]:
    """Grade single practice question, log attempt, update progress/streak/XP/badges."""
    if question.question_type == "mcq" and selected_option_index is None:
        return None, "Please select an option before submitting."
    if question.question_type == "numerical" and (
        numerical_input is None or str(numerical_input).strip() == ""
    ):
        return None, "Please enter a numerical answer before submitting."

    is_correct, err = check_question_answer(
        question,
        selected_option_index=selected_option_index,
        numerical_input=numerical_input,
    )
    if err == "invalid_number":
        return None, "Please enter a valid number or decimal (e.g. 42, 12.5, or 3/4)."
    if err in ("invalid_option", "out_of_range"):
        return None, "Selected option index is out of range."

    safe_time = max(0, min(int(time_spent_seconds or 0), 3600))
    attempt = AptitudeAttempt(
        user_id=user.id,
        question_id=question.id,
        topic_id=question.topic_id,
        category_id=question.category_id,
        mode=mode,
        selected_option_index=int(selected_option_index)
        if question.question_type == "mcq" and selected_option_index is not None
        else None,
        numerical_input=str(numerical_input).strip()
        if question.question_type == "numerical" and numerical_input is not None
        else None,
        is_correct=is_correct,
        time_spent_seconds=safe_time,
        hint_used=bool(hint_used),
        points_awarded=0,
    )
    db.session.add(attempt)

    prog = _apply_progress_update(user.id, question, is_correct, safe_time)
    stats = get_or_create_user_stats(user.id)
    update_aptitude_streak(stats)
    db.session.commit()

    pts = 0
    if is_correct:
        pts = _credit_question_xp(user, stats, question)
        if pts > 0:
            attempt.points_awarded = pts
            db.session.commit()

    unlocked = evaluate_and_unlock_achievements(user)

    return (
        {
            "attempt_id": attempt.id,
            "is_correct": is_correct,
            "points_awarded": pts,
            "total_points": int(stats.total_points or 0),
            "total_xp": int(user.total_xp or 0),
            "current_streak": int(stats.current_streak or 0),
            "best_streak": int(stats.best_streak or 0),
            "question": question.to_dict(include_solution=True),
            "topic_progress": prog.to_dict(),
            "unlocked_badges": unlocked,
        },
        None,
    )


def create_aptitude_session(
    user: User, mode: str, config: dict
) -> tuple[AptitudeSession | None, str | None]:
    """Assemble and persist an interactive timed practice, sectional, mixed, mock, or daily session."""
    mode = (mode or "topic_practice").strip().lower()
    allowed_modes = {
        "topic_practice",
        "timed_practice",
        "sectional_test",
        "mixed_practice",
        "timed_mock",
        "daily_challenge",
        "curated_mock",
    }
    if mode not in allowed_modes:
        return None, f"Unsupported mode '{mode}'."

    difficulty = str(config.get("difficulty") or "mixed").strip().lower()
    if difficulty not in ("all", "mixed", "easy", "medium", "hard"):
        difficulty = "mixed"

    topic = None
    category = None
    q_ids: list[int] = []
    time_limit_seconds: int | None = None
    title = "Aptitude Session"

    if mode in ("topic_practice", "timed_practice"):
        topic_slug = (config.get("topic_slug") or "").strip()
        topic = AptitudeTopic.query.filter_by(slug=topic_slug, is_published=True).first()
        if not topic:
            return None, "Topic not found."
        category = topic.category
        query = AptitudeQuestion.query.filter_by(topic_id=topic.id, is_active=True)
        if difficulty in ("easy", "medium", "hard"):
            query = query.filter_by(difficulty=difficulty)
        pool = query.order_by(AptitudeQuestion.id).all()
        if not pool:
            return None, "No questions match the chosen filter for this topic."
        count = max(1, min(int(config.get("question_count") or len(pool)), len(pool)))
        picked = pool if count == len(pool) else random.sample(pool, count)
        q_ids = [q.id for q in picked]
        if mode == "timed_practice":
            mins = max(1, min(int(config.get("time_limit_minutes") or max(5, count * 2)), 120))
            time_limit_seconds = mins * 60
        title = f"{topic.title} — {'Timed Practice' if mode == 'timed_practice' else 'Topic Practice'}"

    elif mode == "sectional_test":
        cat_slug = (config.get("category_slug") or "").strip()
        category = AptitudeCategory.query.filter_by(slug=cat_slug).first()
        if not category:
            return None, "Category not found for sectional test."
        query = AptitudeQuestion.query.filter_by(category_id=category.id, is_active=True)
        if difficulty in ("easy", "medium", "hard"):
            query = query.filter_by(difficulty=difficulty)
        pool = query.all()
        if not pool:
            return None, "No questions found in this category."
        count = max(3, min(int(config.get("question_count") or 15), 50, len(pool)))
        picked = random.sample(pool, count)
        q_ids = [q.id for q in picked]
        mins = max(3, min(int(config.get("time_limit_minutes") or 20), 180))
        time_limit_seconds = mins * 60
        title = f"{category.name} Sectional Test ({count} Qs)"

    elif mode == "mixed_practice":
        cat_slugs = config.get("categories") or []
        query = AptitudeQuestion.query.filter_by(is_active=True)
        if cat_slugs:
            cats = AptitudeCategory.query.filter(AptitudeCategory.slug.in_(cat_slugs)).all()
            if cats:
                query = query.filter(AptitudeQuestion.category_id.in_([c.id for c in cats]))
        if difficulty in ("easy", "medium", "hard"):
            query = query.filter_by(difficulty=difficulty)
        pool = query.all()
        if not pool:
            return None, "No matching questions available."
        count = max(3, min(int(config.get("question_count") or 12), 50, len(pool)))
        picked = random.sample(pool, count)
        q_ids = [q.id for q in picked]
        if int(config.get("time_limit_minutes") or 0) > 0:
            time_limit_seconds = max(1, min(int(config["time_limit_minutes"]), 180)) * 60
        title = f"Mixed Aptitude Practice ({count} Qs)"

    elif mode == "timed_mock":
        cats = AptitudeCategory.query.order_by(AptitudeCategory.sort_order).all()
        cat_slugs = config.get("categories") or [c.slug for c in cats]
        selected_cats = [c for c in cats if c.slug in cat_slugs] or cats
        requested_total = max(6, min(int(config.get("question_count") or 30), 60))
        per_cat = max(1, requested_total // max(1, len(selected_cats)))
        remainder = requested_total - per_cat * len(selected_cats)

        chosen: list[AptitudeQuestion] = []
        used_ids: set[int] = set()
        for idx, cat in enumerate(selected_cats):
            take = per_cat + (1 if idx < remainder else 0)
            q_query = AptitudeQuestion.query.filter_by(category_id=cat.id, is_active=True)
            if difficulty in ("easy", "medium", "hard"):
                q_query = q_query.filter_by(difficulty=difficulty)
            pool = q_query.all()
            if pool:
                picked = random.sample(pool, min(take, len(pool)))
                chosen.extend(picked)
                used_ids.update(q.id for q in picked)

        if len(chosen) < requested_total:
            extra_pool = AptitudeQuestion.query.filter(
                AptitudeQuestion.is_active.is_(True),
                AptitudeQuestion.category_id.in_([c.id for c in selected_cats]),
                ~AptitudeQuestion.id.in_(used_ids or {-1}),
            ).all()
            need = min(requested_total - len(chosen), len(extra_pool))
            if need > 0:
                chosen.extend(random.sample(extra_pool, need))

        if not chosen:
            return None, "Could not select questions for timed mock test."
        q_ids = [q.id for q in chosen]
        mins = max(5, min(int(config.get("time_limit_minutes") or 35), 180))
        time_limit_seconds = mins * 60
        title = f"Full-Length Timed Mock ({len(q_ids)} Qs)"

    elif mode == "daily_challenge":
        daily = get_or_create_daily_aptitude_challenge()
        if not daily or not daily.question_ids_json:
            return None, "Daily Aptitude Challenge is unavailable right now."
        q_ids = list(daily.question_ids_json)
        time_limit_seconds = 360
        title = f"{daily.title or 'Daily Aptitude Challenge'} ({daily.challenge_date.isoformat()})"

    mock_test_id = None
    snapshot_rows = None
    max_marks = None

    if mode == "curated_mock":
        mid = config.get("mock_test_id")
        mock = db.session.get(AptitudeMockTest, int(mid)) if mid else None
        if not mock or mock.status != "published" or not mock.is_available:
            return None, "Requested mock test is not published or available."
        now_dt = utcnow()
        if mock.starts_at and now_dt < mock.starts_at:
            return None, "This mock test is not open yet."
        if mock.ends_at and now_dt > mock.ends_at:
            return None, "This mock test window has ended."

        snap = list(mock.question_snapshot_json or [])
        if not snap and mock.question_ids_json:
            qs_map = {
                q.id: q
                for q in AptitudeQuestion.query.filter(AptitudeQuestion.id.in_(mock.question_ids_json)).all()
            }
            for order_i, qid in enumerate(mock.question_ids_json, start=1):
                q_obj = qs_map.get(qid)
                if q_obj:
                    snap.append(
                        {
                            "question_id": q_obj.id,
                            "order_num": order_i,
                            "topic_id": q_obj.topic_id,
                            "topic_title": q_obj.topic.title if q_obj.topic else "",
                            "category_id": q_obj.category_id,
                            "category_name": q_obj.category.name if q_obj.category else "",
                            "difficulty": q_obj.difficulty,
                            "question_type": q_obj.question_type,
                            "prompt": q_obj.prompt,
                            "visual_spec": q_obj.visual_spec_json,
                            "options": list(q_obj.options_json or []),
                            "correct_option_index": q_obj.correct_option_index,
                            "numerical_answer": q_obj.numerical_answer,
                            "numerical_tolerance": float(q_obj.numerical_tolerance or 0.01),
                            "explanation": q_obj.explanation,
                            "approach": q_obj.approach,
                            "shortcut": q_obj.shortcut,
                            "wrong_options_note": q_obj.wrong_options_note,
                            "marks": float(mock.marks_per_question or 1.0),
                            "negative_marks": float(mock.negative_marking or 0.0),
                        }
                    )
        if not snap:
            return None, "This mock test has no questions."
        if mock.shuffle_questions:
            random.shuffle(snap)
        q_ids = [item["question_id"] for item in snap]
        snapshot_rows = snap
        mock_test_id = mock.id
        category = mock.category
        time_limit_seconds = max(60, int(mock.duration_minutes or 30) * 60)
        max_marks = round(sum(float(s.get("marks") or mock.marks_per_question or 1.0) for s in snap), 2)
        title = mock.title
        config = {
            **dict(config or {}),
            "show_explanations_after_submit": mock.show_explanations_after_submit,
            "marks_per_question": float(mock.marks_per_question or 1.0),
            "negative_marking": float(mock.negative_marking or 0.0),
        }

    session = AptitudeSession(
        user_id=user.id,
        mode=mode,
        title=title,
        category_id=category.id if category else None,
        topic_id=topic.id if topic else None,
        mock_test_id=mock_test_id,
        difficulty_filter=difficulty,
        config_json=dict(config or {}),
        question_ids_json=q_ids,
        question_snapshot_json=snapshot_rows,
        answers_json={"choices": {}, "marked": []},
        time_limit_seconds=time_limit_seconds,
        total_questions=len(q_ids),
        unattempted_count=len(q_ids),
        max_marks=max_marks,
        status="in_progress",
    )
    db.session.add(session)
    db.session.commit()
    return session, None


def get_session_payload(user: User, session: AptitudeSession) -> dict:
    """Return session state and questions (solutions strictly masked until submitted)."""
    include_sol = session.status == "submitted"
    show_expl = bool((session.config_json or {}).get("show_explanations_after_submit", True))

    if session.question_snapshot_json:
        ordered_qs = []
        for s in session.question_snapshot_json:
            item = {
                "id": s["question_id"],
                "topic_id": s.get("topic_id"),
                "topic_title": s.get("topic_title"),
                "category_id": s.get("category_id"),
                "category_name": s.get("category_name"),
                "question_type": s.get("question_type", "mcq"),
                "difficulty": s.get("difficulty", "medium"),
                "prompt": s.get("prompt", ""),
                "visual_spec": s.get("visual_spec"),
                "options": s.get("options") or [],
                "marks": float(s.get("marks") or 1.0),
                "negative_marks": float(s.get("negative_marks") or 0.0),
                "xp_value": 4,
                "has_hint": False,
            }
            if include_sol:
                item.update(
                    {
                        "correct_option_index": s.get("correct_option_index"),
                        "numerical_answer": s.get("numerical_answer"),
                        "explanation": (s.get("explanation") or "") if show_expl else "Explanations hidden for this test configuration.",
                        "approach": s.get("approach") or "" if show_expl else "",
                        "shortcut": s.get("shortcut") or "" if show_expl else "",
                        "wrong_options_note": s.get("wrong_options_note") or "" if show_expl else "",
                    }
                )
            ordered_qs.append(item)
        return {
            "session": session.to_dict(),
            "questions": ordered_qs,
            "answers": session.answers_json or {"choices": {}, "marked": []},
        }

    q_ids = list(session.question_ids_json or [])
    qs = AptitudeQuestion.query.filter(AptitudeQuestion.id.in_(q_ids or [-1])).all()
    q_map = {q.id: q for q in qs}

    ordered_qs = []
    for qid in q_ids:
        q = q_map.get(qid)
        if q:
            ordered_qs.append(q.to_dict(include_solution=include_sol))

    return {
        "session": session.to_dict(),
        "questions": ordered_qs,
        "answers": session.answers_json or {"choices": {}, "marked": []},
    }


def save_session_state(user: User, session: AptitudeSession, payload: dict) -> tuple[dict | None, str | None]:
    """Persist in-progress choices, marked-for-review flags, and elapsed time."""
    if session.status != "in_progress":
        return None, "Submitted sessions are read-only."

    existing = dict(session.answers_json or {"choices": {}, "marked": []})
    if "choices" in payload and isinstance(payload["choices"], dict):
        cleaned_choices = {}
        for k, v in payload["choices"].items():
            if v is None or v == {}:
                continue
            cleaned_choices[str(k)] = v
        existing["choices"] = cleaned_choices
    if "marked" in payload and isinstance(payload["marked"], list):
        existing["marked"] = [int(x) for x in payload["marked"] if str(x).isdigit()]
    session.answers_json = existing

    if payload.get("time_taken_seconds") is not None:
        try:
            elapsed = max(int(session.time_taken_seconds or 0), int(payload["time_taken_seconds"]))
            if session.time_limit_seconds:
                elapsed = min(elapsed, int(session.time_limit_seconds))
            session.time_taken_seconds = elapsed
        except (TypeError, ValueError):
            pass

    db.session.commit()
    return get_session_payload(user, session), None


def submit_aptitude_session(
    user: User, session: AptitudeSession, payload: dict
) -> tuple[dict | None, str | None]:
    """Grade entire test session strictly server-side, compute detailed breakdown, award points & badges."""
    if session.status == "submitted":
        data = get_session_payload(user, session)
        data["unlocked_badges"] = []
        return data, None

    state = dict(session.answers_json or {"choices": {}, "marked": []})
    if isinstance(payload.get("choices"), dict):
        state["choices"] = {str(k): v for k, v in payload["choices"].items() if v is not None}
    if isinstance(payload.get("marked"), list):
        state["marked"] = [int(x) for x in payload["marked"] if str(x).isdigit()]

    if payload.get("time_taken_seconds") is not None:
        try:
            t_sec = max(0, int(payload["time_taken_seconds"]))
            if session.time_limit_seconds:
                t_sec = min(t_sec, int(session.time_limit_seconds))
            session.time_taken_seconds = t_sec
        except (TypeError, ValueError):
            pass

    q_ids = list(session.question_ids_json or [])
    qs = AptitudeQuestion.query.filter(AptitudeQuestion.id.in_(q_ids or [-1])).all()
    q_map = {q.id: q for q in qs}
    snap_map = {s["question_id"]: s for s in (session.question_snapshot_json or [])}
    choices_map = state.get("choices") or {}

    correct = 0
    incorrect = 0
    unattempted = 0
    marks_scored = 0.0
    max_marks = 0.0
    section_stats: dict[str, dict] = {}
    diff_stats: dict[str, dict] = {
        "easy": {"total": 0, "correct": 0},
        "medium": {"total": 0, "correct": 0},
        "hard": {"total": 0, "correct": 0},
    }
    topic_stats: dict[int, dict] = {}
    per_question_result: dict[str, dict] = {}
    newly_solved_qs: list[AptitudeQuestion] = []

    avg_q_time = max(
        1, int((session.time_taken_seconds or len(q_ids) * 20) / max(1, len(q_ids)))
    )

    for qid in q_ids:
        q = q_map.get(qid)
        snap = snap_map.get(qid)
        if not q and not snap:
            continue

        qtype = snap.get("question_type") if snap else q.question_type
        q_marks = float(snap.get("marks") if snap else (q.marks if q and q.marks is not None else 1.0))
        q_neg = float(snap.get("negative_marks") if snap else (q.negative_marks if q and q.negative_marks is not None else 0.0))
        max_marks += q_marks

        ans_obj = choices_map.get(str(qid)) or choices_map.get(qid)
        if not isinstance(ans_obj, dict):
            if ans_obj is None:
                sel_idx, num_val = None, None
            elif qtype == "numerical":
                sel_idx, num_val = None, ans_obj
            else:
                sel_idx, num_val = ans_obj, None
        else:
            sel_idx = ans_obj.get("selected_option_index")
            num_val = ans_obj.get("numerical_input")

        attempted_flag = (
            (sel_idx is not None and sel_idx != "")
            if qtype == "mcq"
            else (num_val is not None and str(num_val).strip() != "")
        )

        is_ok = False
        if not attempted_flag:
            unattempted += 1
            status_label = "unattempted"
        else:
            if snap:
                if qtype == "numerical":
                    parsed = _parse_numeric(num_val)
                    n_ans = snap.get("numerical_answer")
                    tol = max(1e-6, float(snap.get("numerical_tolerance") or 0.01))
                    is_ok = parsed is not None and n_ans is not None and abs(parsed - float(n_ans)) <= tol
                else:
                    try:
                        opts_snap = snap.get("options") or []
                        idx_val = int(sel_idx)
                        is_ok = 0 <= idx_val < len(opts_snap) and idx_val == int(snap.get("correct_option_index"))
                    except (TypeError, ValueError):
                        is_ok = False
            else:
                is_ok, _err = check_question_answer(
                    q, selected_option_index=sel_idx, numerical_input=num_val
                )
            if is_ok:
                correct += 1
                marks_scored += q_marks
                status_label = "correct"
                if q:
                    newly_solved_qs.append(q)
            else:
                incorrect += 1
                marks_scored -= q_neg
                status_label = "incorrect"

            if q:
                attempt = AptitudeAttempt(
                    user_id=user.id,
                    question_id=q.id,
                    topic_id=q.topic_id,
                    category_id=q.category_id,
                    session_id=session.id,
                    mode=session.mode,
                    selected_option_index=int(sel_idx)
                    if qtype == "mcq" and sel_idx is not None and str(sel_idx).lstrip("-").isdigit()
                    else None,
                    numerical_input=str(num_val).strip()
                    if qtype == "numerical" and num_val is not None
                    else None,
                    is_correct=is_ok,
                    time_spent_seconds=avg_q_time,
                    hint_used=False,
                    points_awarded=0,
                )
                db.session.add(attempt)
                _apply_progress_update(user.id, q, is_ok, avg_q_time)

        cat_name = snap.get("category_name") if snap else (q.category.name if q and q.category else "General")
        cat_slug = str(snap.get("category_id") or cat_name) if snap else (q.category.slug if q and q.category else "general")
        sec = section_stats.setdefault(
            cat_slug,
            {"slug": cat_slug, "name": cat_name or "General", "total": 0, "attempted": 0, "correct": 0},
        )
        sec["total"] += 1
        if attempted_flag:
            sec["attempted"] += 1
        if is_ok:
            sec["correct"] += 1

        q_diff = snap.get("difficulty", "medium") if snap else q.difficulty
        d_bucket = diff_stats.setdefault(q_diff, {"total": 0, "correct": 0})
        d_bucket["total"] += 1
        if is_ok:
            d_bucket["correct"] += 1

        if q and q.topic:
            t_bucket = topic_stats.setdefault(
                q.topic.id,
                {
                    "topic_id": q.topic.id,
                    "slug": q.topic.slug,
                    "title": q.topic.title,
                    "total": 0,
                    "correct": 0,
                },
            )
            t_bucket["total"] += 1
            if is_ok:
                t_bucket["correct"] += 1

        per_question_result[str(qid)] = {
            "status": status_label,
            "is_correct": is_ok,
            "selected_option_index": sel_idx,
            "numerical_input": num_val,
        }

    total_qs = len(q_ids)
    accuracy = round((100.0 * correct) / max(1, total_qs), 1)

    for sec in section_stats.values():
        sec["accuracy_pct"] = round((100.0 * sec["correct"]) / max(1, sec["total"]), 1)

    weak_topics = []
    for tb in topic_stats.values():
        t_acc = round((100.0 * tb["correct"]) / max(1, tb["total"]), 1)
        tb["accuracy_pct"] = t_acc
        if t_acc < 70.0:
            weak_topics.append(tb)
    weak_topics.sort(key=lambda r: (r["accuracy_pct"], -r["total"]))

    session.answers_json = state
    session.total_questions = total_qs
    session.correct_count = correct
    session.incorrect_count = incorrect
    session.unattempted_count = unattempted
    session.accuracy_pct = accuracy
    session.marks_scored = round(marks_scored, 2)
    session.max_marks = round(max_marks, 2)
    session.status = "submitted"
    session.submitted_at = utcnow()
    session.report_json = {
        "section_breakdown": list(section_stats.values()),
        "difficulty_breakdown": diff_stats,
        "weak_topics": weak_topics[:8],
        "per_question": per_question_result,
    }

    stats = get_or_create_user_stats(user.id)
    if total_qs - unattempted > 0:
        update_aptitude_streak(stats)

    if session.mode in ("timed_mock", "sectional_test", "curated_mock"):
        if accuracy > float(stats.best_mock_accuracy or 0.0):
            stats.best_mock_accuracy = accuracy
        if correct > int(stats.best_mock_score or 0):
            stats.best_mock_score = correct

    db.session.commit()

    total_awarded = 0
    for q in newly_solved_qs:
        total_awarded += _credit_question_xp(user, stats, q)

    if session.mode in ("timed_mock", "curated_mock") and accuracy >= 60.0 and total_qs >= 5:
        bonus_ok, _ = award_xp(
            user,
            20,
            "aptitude_mock",
            session.id,
            f"Completed Mock Test ({correct}/{total_qs}, {accuracy}%)",
        )
        if bonus_ok:
            stats.total_points = int(stats.total_points or 0) + 20
            total_awarded += 20
    elif session.mode == "sectional_test" and accuracy >= 60.0:
        bonus_ok, _ = award_xp(
            user,
            10,
            "aptitude_sectional",
            session.id,
            f"Completed Sectional Test ({correct}/{total_qs}, {accuracy}%)",
        )
        if bonus_ok:
            stats.total_points = int(stats.total_points or 0) + 10
            total_awarded += 10
    elif session.mode == "daily_challenge":
        daily = get_or_create_daily_aptitude_challenge()
        if daily:
            ud = AptitudeUserDaily.query.filter_by(user_id=user.id, daily_id=daily.id).first()
            if not ud:
                ud = AptitudeUserDaily(user_id=user.id, daily_id=daily.id)
                db.session.add(ud)
            ud.attempts_count = int(ud.attempts_count or 0) + 1
            if correct > int(ud.best_score or 0):
                ud.best_score = correct
            if correct >= total_qs and total_qs > 0:
                ud.completed = True
                if not ud.completed_at:
                    ud.completed_at = utcnow()
                d_bonus_ok, _ = award_xp(
                    user,
                    int(daily.bonus_points or 15),
                    "aptitude_daily",
                    daily.id,
                    f"Completed Aptitude Daily Challenge ({daily.challenge_date.isoformat()})",
                )
                if d_bonus_ok:
                    stats.total_points = int(stats.total_points or 0) + int(daily.bonus_points or 15)
                    ud.points_awarded = int(daily.bonus_points or 15)
                    total_awarded += int(daily.bonus_points or 15)

    session.points_awarded = total_awarded
    db.session.commit()

    unlocked = evaluate_and_unlock_achievements(user)

    result = get_session_payload(user, session)
    result["unlocked_badges"] = unlocked
    return result, None


def get_aptitude_leaderboard(limit: int = 15) -> list[dict]:
    """Return top real platform users ranked by aptitude points and accuracy."""
    rows = (
        db.session.query(User, AptitudeUserStats)
        .join(AptitudeUserStats, AptitudeUserStats.user_id == User.id)
        .filter(AptitudeUserStats.total_points > 0)
        .order_by(
            desc(AptitudeUserStats.total_points),
            desc(AptitudeUserStats.best_mock_accuracy),
            desc(AptitudeUserStats.best_streak),
            User.id.asc(),
        )
        .limit(limit)
        .all()
    )
    output = []
    for rank, (u, st) in enumerate(rows, start=1):
        topics_done = AptitudeTopicProgress.query.filter_by(
            user_id=u.id, status="completed"
        ).count()
        output.append(
            {
                "rank": rank,
                "user_id": u.id,
                "full_name": u.full_name,
                "total_points": int(st.total_points or 0),
                "current_streak": int(st.current_streak or 0),
                "best_mock_accuracy": round(float(st.best_mock_accuracy or 0.0), 1),
                "topics_completed": topics_done,
            }
        )
    return output


def get_aptitude_dashboard(user: User) -> dict:
    """Build complete student Aptitude Arena dashboard payload."""
    categories = (
        AptitudeCategory.query.filter_by(status="published")
        .order_by(AptitudeCategory.sort_order)
        .all()
    )
    active_cat_ids = {c.id for c in categories}
    all_topics = (
        AptitudeTopic.query.filter(
            AptitudeTopic.is_published.is_(True),
            AptitudeTopic.category_id.in_(active_cat_ids or {-1}),
        )
        .order_by(AptitudeTopic.category_id, AptitudeTopic.topic_number)
        .all()
    )
    progress_rows = AptitudeTopicProgress.query.filter_by(user_id=user.id).all()
    prog_by_topic = {p.topic_id: p for p in progress_rows}

    q_counts_raw = (
        db.session.query(AptitudeQuestion.topic_id, func.count(AptitudeQuestion.id))
        .filter(AptitudeQuestion.is_active.is_(True))
        .group_by(AptitudeQuestion.topic_id)
        .all()
    )
    q_count_by_topic = {tid: int(cnt) for tid, cnt in q_counts_raw}

    cat_cards = []
    topics_completed = 0
    total_unique_correct = set()
    total_attempts = 0
    total_correct = 0

    for p in progress_rows:
        if p.status == "completed":
            topics_completed += 1
        total_unique_correct.update(p.unique_correct_ids_json or [])
        total_attempts += int(p.questions_attempted or 0)
        total_correct += int(p.correct_count or 0)

    for cat in categories:
        cat_topics = [t for t in all_topics if t.category_id == cat.id]
        cat_completed = sum(
            1
            for t in cat_topics
            if prog_by_topic.get(t.id) and prog_by_topic[t.id].status == "completed"
        )
        cat_started = sum(
            1
            for t in cat_topics
            if prog_by_topic.get(t.id) and prog_by_topic[t.id].status in ("in_progress", "completed")
        )
        cat_q_count = sum(q_count_by_topic.get(t.id, 0) for t in cat_topics)
        cat_mod_count = AptitudeModule.query.filter_by(category_id=cat.id).count()
        cat_cards.append(
            {
                **cat.to_dict(),
                "module_count": cat_mod_count,
                "topic_count": len(cat_topics),
                "question_count": cat_q_count,
                "completed_topics": cat_completed,
                "in_progress_topics": cat_started,
                "progress_pct": round(100.0 * cat_completed / max(1, len(cat_topics)), 1),
            }
        )

    # Continue learning + weak/recommended
    in_progress_list = sorted(
        [
            (p, next((t for t in all_topics if t.id == p.topic_id), None))
            for p in progress_rows
            if p.status == "in_progress"
        ],
        key=lambda item: item[0].last_practiced_at or datetime.min,
        reverse=True,
    )
    continue_learning = []
    for p, t in in_progress_list[:4]:
        if t:
            continue_learning.append(
                {
                    **t.to_dict(include_content=False),
                    "question_count": q_count_by_topic.get(t.id, 0),
                    "progress": p.to_dict(),
                }
            )
    if not continue_learning:
        for t in all_topics[:3]:
            continue_learning.append(
                {
                    **t.to_dict(include_content=False),
                    "question_count": q_count_by_topic.get(t.id, 0),
                    "progress": None,
                }
            )

    weak_topics = []
    for p in progress_rows:
        if p.questions_attempted >= 1 and p.accuracy_pct < 70.0:
            t = next((tp for tp in all_topics if tp.id == p.topic_id), None)
            if t:
                weak_topics.append(
                    {
                        "slug": t.slug,
                        "title": t.title,
                        "category_name": t.category.name if t.category else "",
                        "accuracy_pct": round(float(p.accuracy_pct or 0.0), 1),
                        "questions_attempted": p.questions_attempted,
                        "priority_level": t.priority_level,
                    }
                )
    weak_topics.sort(key=lambda x: x["accuracy_pct"])

    # Suggested Core starter / next topics not yet completed
    completed_slugs = {
        t.slug
        for t in all_topics
        if prog_by_topic.get(t.id) and prog_by_topic[t.id].status == "completed"
    }
    recommended_topics = []
    for t in all_topics:
        if t.slug in completed_slugs:
            continue
        prereqs = t.prerequisite_slugs_json or []
        if all(pr in completed_slugs for pr in prereqs):
            recommended_topics.append(
                {
                    "slug": t.slug,
                    "title": t.title,
                    "category_name": t.category.name if t.category else "",
                    "priority_level": t.priority_level,
                    "reason": "Weak accuracy — revise concepts & solve 3 more"
                    if any(w["slug"] == t.slug for w in weak_topics)
                    else ("Core milestone ready" if t.priority_level == "Core" else "Prerequisites unlocked"),
                }
            )
        if len(recommended_topics) >= 6:
            break

    # Weekly 7-day progress
    today = datetime.now(timezone.utc).date()
    start_dt = datetime.combine(today - timedelta(days=6), datetime.min.time())
    week_attempts = AptitudeAttempt.query.filter(
        AptitudeAttempt.user_id == user.id,
        AptitudeAttempt.created_at >= start_dt,
    ).all()
    day_buckets: dict[date, dict] = {
        today - timedelta(days=offset): {"attempted": 0, "correct": 0}
        for offset in range(6, -1, -1)
    }
    for att in week_attempts:
        d = att.created_at.date()
        if d in day_buckets:
            day_buckets[d]["attempted"] += 1
            if att.is_correct:
                day_buckets[d]["correct"] += 1

    weekly_days = []
    week_att_total = 0
    week_cor_total = 0
    for d in sorted(day_buckets.keys()):
        b = day_buckets[d]
        week_att_total += b["attempted"]
        week_cor_total += b["correct"]
        weekly_days.append(
            {
                "date": d.isoformat(),
                "label": d.strftime("%a"),
                "attempted": b["attempted"],
                "correct": b["correct"],
                "accuracy_pct": round(100.0 * b["correct"] / max(1, b["attempted"]), 1)
                if b["attempted"] > 0
                else 0.0,
            }
        )

    # Stats & Daily Challenge
    stats = get_or_create_user_stats(user.id)
    daily = get_or_create_daily_aptitude_challenge()
    daily_payload = None
    if daily:
        ud = AptitudeUserDaily.query.filter_by(user_id=user.id, daily_id=daily.id).first()
        daily_payload = {
            "id": daily.id,
            "date": daily.challenge_date.isoformat(),
            "question_count": len(daily.question_ids_json or []),
            "bonus_points": daily.bonus_points,
            "attempts_count": ud.attempts_count if ud else 0,
            "best_score": ud.best_score if ud else 0,
            "completed": bool(ud and ud.completed),
        }

    # Recent sessions
    recent_sessions = (
        AptitudeSession.query.filter_by(user_id=user.id)
        .order_by(AptitudeSession.started_at.desc())
        .limit(8)
        .all()
    )

    now_dt = utcnow()
    published_mocks = [
        m.to_dict()
        for m in AptitudeMockTest.query.filter_by(status="published", is_available=True)
        .order_by(AptitudeMockTest.created_at.desc())
        .limit(12)
        .all()
        if (not m.starts_at or m.starts_at <= now_dt) and (not m.ends_at or m.ends_at >= now_dt)
    ]

    # Aptitude badges
    apt_badges = Achievement.query.filter(Achievement.slug.like("aptitude-%")).order_by(Achievement.id).all()
    unlocked_rows = {
        ua.achievement_id: ua
        for ua in UserAchievement.query.filter_by(user_id=user.id).all()
    }
    badges_payload = [
        {
            **b.to_dict(),
            "unlocked": b.id in unlocked_rows,
            "unlocked_at": unlocked_rows[b.id].unlocked_at.isoformat()
            if b.id in unlocked_rows
            else None,
        }
        for b in apt_badges
    ]

    practiced_today = stats.last_practice_date == today
    reminder_msg = None
    if not practiced_today:
        if stats.current_streak > 0:
            reminder_msg = f"Keep your {stats.current_streak}-day aptitude streak alive today — solve at least 1 question or today's Daily Challenge."
        else:
            reminder_msg = "Daily practice reminder: complete today's 3-question Daily Aptitude Challenge (+15 XP bonus)."

    db.session.commit()

    return {
        "categories": cat_cards,
        "overview": {
            "total_topics": len(all_topics),
            "topics_completed": topics_completed,
            "completion_pct": round(100.0 * topics_completed / max(1, len(all_topics)), 1),
            "questions_solved": len(total_unique_correct),
            "total_attempts": total_attempts,
            "overall_accuracy_pct": round(100.0 * total_correct / max(1, total_attempts), 1)
            if total_attempts > 0
            else 0.0,
            "total_points": int(stats.total_points or 0),
            "current_streak": int(stats.current_streak or 0),
            "best_streak": int(stats.best_streak or 0),
            "best_mock_accuracy": round(float(stats.best_mock_accuracy or 0.0), 1),
            "best_mock_score": int(stats.best_mock_score or 0),
            "practiced_today": practiced_today,
        },
        "reminder_message": reminder_msg,
        "continue_learning": continue_learning,
        "weak_topics": weak_topics[:6],
        "recommended_topics": recommended_topics,
        "weekly_progress": {
            "days": weekly_days,
            "attempted": week_att_total,
            "correct": week_cor_total,
            "accuracy_pct": round(100.0 * week_cor_total / max(1, week_att_total), 1)
            if week_att_total > 0
            else 0.0,
        },
        "daily_challenge": daily_payload,
        "published_mocks": published_mocks,
        "recent_sessions": [s.to_dict() for s in recent_sessions],
        "achievements": badges_payload,
        "leaderboard": get_aptitude_leaderboard(12),
    }
