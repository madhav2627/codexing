from datetime import datetime, timezone

from flask import Blueprint, g, jsonify, request
from sqlalchemy import func

from app.auth.security import (
    hash_password,
    login_required,
    revoke_all_user_sessions,
    validate_password_strength,
    verify_password,
)
from app.extensions import db
from app.models.community import ActivityFeed
from app.models.contest import ContestParticipant, ContestSubmission
from app.models.language import Language, UserLanguage
from app.models.learning import Lesson, LessonProgress
from app.models.problem import Problem
from app.models.submission import Achievement, Submission, UserAchievement
from app.models.user import User, UserSession
from app.services.daily_service import (
    get_or_create_todays_challenge,
    has_completed_daily,
    seconds_until_next_daily,
)
from app.services.xp_service import get_leaderboard_rows, get_solved_problem_ids, get_user_rank

student_api = Blueprint("student_api", __name__, url_prefix="/api")


def _time_greeting() -> str:
    hour = datetime.now().hour
    if hour < 12:
        return "Good morning"
    if hour < 17:
        return "Good afternoon"
    return "Good evening"


@student_api.get("/languages")
def list_languages():
    langs = Language.query.filter_by(is_enabled=True).order_by(Language.sort_order).all()
    return jsonify({"languages": [l.to_dict() for l in langs]})


@student_api.get("/dashboard")
@login_required()
def get_dashboard():
    user = g.current_user
    solved_ids = get_solved_problem_ids(user.id)
    rank_info = get_user_rank(user.id, period="all")

    # Continue Learning: find first incomplete published lesson in preferred language or python
    pref_lang = user.preferred_language
    lesson_q = Lesson.query.filter_by(is_published=True)
    if pref_lang and pref_lang.has_curriculum:
        lesson_q = lesson_q.filter_by(language_id=pref_lang.id)
    else:
        py = Language.query.filter_by(slug="python").first()
        if py:
            lesson_q = lesson_q.filter_by(language_id=py.id)

    all_lessons = lesson_q.order_by(Lesson.module_number).all()
    progress_rows = {
        lp.lesson_id: lp
        for lp in LessonProgress.query.filter_by(user_id=user.id).all()
    }
    completed_lessons = sum(
        1 for l in all_lessons if progress_rows.get(l.id) and progress_rows[l.id].status == "completed"
    )
    next_lesson = None
    for l in all_lessons:
        pr = progress_rows.get(l.id)
        if not pr or pr.status != "completed":
            next_lesson = l
            break
    if not next_lesson and all_lessons:
        next_lesson = all_lessons[-1]

    # Daily challenge
    daily = get_or_create_todays_challenge()
    daily_payload = None
    if daily and daily.problem:
        daily_payload = {
            "id": daily.id,
            "date": daily.challenge_date.isoformat(),
            "bonus_xp": daily.bonus_xp,
            "seconds_remaining": seconds_until_next_daily(),
            "completed": has_completed_daily(user.id, daily),
            "problem": daily.problem.to_student_dict(include_details=False),
        }

    # Compact recent activity (user's recent submissions + unlocked achievements)
    recent_subs = (
        Submission.query.filter_by(user_id=user.id)
        .order_by(Submission.created_at.desc())
        .limit(5)
        .all()
    )
    recent_activity = [
        {
            "id": s.id,
            "problem_title": s.problem.title if s.problem else "Unknown",
            "problem_slug": s.problem.slug if s.problem else "",
            "status": s.status,
            "xp_awarded": s.xp_awarded,
            "created_at": s.created_at.isoformat() if s.created_at else None,
        }
        for s in recent_subs
    ]

    # Small friends leaderboard preview (top 5)
    leaderboard_preview = get_leaderboard_rows(period="all", limit=5)

    return jsonify(
        {
            "greeting": f"{_time_greeting()}, {user.first_name}.",
            "subtitle": "Ready to solve something today?",
            "user": user.to_public_dict(include_email=True),
            "stats": {
                "problems_solved": len(solved_ids),
                "total_xp": user.total_xp,
                "current_streak": user.current_streak,
                "global_rank": rank_info["rank"] if rank_info else 1,
            },
            "continue_learning": {
                "completed_count": completed_lessons,
                "total_count": len(all_lessons),
                "next_lesson": next_lesson.to_dict(include_content=False) if next_lesson else None,
            },
            "daily_challenge": daily_payload,
            "recent_activity": recent_activity,
            "leaderboard_preview": leaderboard_preview,
        }
    )


def _build_profile_payload(target_user: User, viewer: User) -> dict:
    include_private = viewer.id == target_user.id or viewer.is_admin_or_host
    solved_ids = list(get_solved_problem_ids(target_user.id))

    breakdown = {"easy": 0, "medium": 0, "hard": 0}
    totals = {"easy": 0, "medium": 0, "hard": 0}
    for diff, cnt in (
        db.session.query(Problem.difficulty, func.count(Problem.id))
        .filter(Problem.status == "published")
        .group_by(Problem.difficulty)
        .all()
    ):
        if diff in totals:
            totals[diff] = int(cnt)

    if solved_ids:
        for diff, cnt in (
            db.session.query(Problem.difficulty, func.count(Problem.id))
            .filter(Problem.id.in_(solved_ids))
            .group_by(Problem.difficulty)
            .all()
        ):
            if diff in breakdown:
                breakdown[diff] = int(cnt)

    total_lessons = Lesson.query.filter_by(is_published=True).count()
    completed_lessons = LessonProgress.query.filter_by(user_id=target_user.id, status="completed").count()

    unlocked_map = {
        ua.achievement_id: ua.unlocked_at.isoformat()
        for ua in UserAchievement.query.filter_by(user_id=target_user.id).all()
    }
    achievements = []
    for ach in Achievement.query.order_by(Achievement.sort_order).all():
        item = ach.to_dict()
        item["unlocked"] = ach.id in unlocked_map
        item["unlocked_at"] = unlocked_map.get(ach.id)
        achievements.append(item)

    recent_subs = (
        Submission.query.filter_by(user_id=target_user.id)
        .order_by(Submission.created_at.desc())
        .limit(10)
        .all()
    )

    participations = (
        ContestParticipant.query.filter_by(user_id=target_user.id)
        .order_by(ContestParticipant.registered_at.desc())
        .all()
    )
    contest_history = []
    for part in participations:
        c = part.contest
        if not c:
            continue
        score = (
            db.session.query(func.coalesce(func.sum(ContestSubmission.score_awarded), 0))
            .filter_by(contest_id=c.id, user_id=target_user.id)
            .scalar()
        )
        solved_in_c = (
            db.session.query(func.count(func.distinct(ContestSubmission.problem_id)))
            .filter_by(contest_id=c.id, user_id=target_user.id, status="accepted")
            .scalar()
        )
        contest_history.append(
            {
                "contest_id": c.id,
                "title": c.title,
                "slug": c.slug,
                "status": c.computed_status,
                "score": int(score or 0),
                "problems_solved": int(solved_in_c or 0),
                "registered_at": part.registered_at.isoformat(),
            }
        )

    rank_info = get_user_rank(target_user.id, period="all")
    user_langs = [ul.language.to_dict() for ul in target_user.user_languages if ul.language]

    return {
        "user": target_user.to_public_dict(include_email=include_private),
        "rank": rank_info["rank"] if rank_info else None,
        "problems_solved": len(solved_ids),
        "difficulty_breakdown": breakdown,
        "difficulty_totals": totals,
        "learning_progress": {
            "completed": completed_lessons,
            "total": total_lessons,
        },
        "languages": user_langs,
        "achievements": achievements,
        "recent_submissions": [s.to_dict(include_code=False) for s in recent_subs],
        "contest_history": contest_history,
    }


@student_api.get("/profile")
@login_required()
def get_my_profile():
    return jsonify(_build_profile_payload(g.current_user, g.current_user))


@student_api.get("/users/<int:user_id>")
@login_required()
def get_user_profile(user_id: int):
    target = db.session.get(User, user_id)
    if not target or (target.status == "suspended" and not g.current_user.is_admin_or_host):
        return jsonify({"error": "User not found."}), 404
    return jsonify(_build_profile_payload(target, g.current_user))


@student_api.put("/settings")
@login_required()
def update_settings():
    user = g.current_user
    data = request.get_json(silent=True) or {}

    if "full_name" in data:
        name = (data.get("full_name") or "").strip()
        if len(name) < 2 or len(name) > 120:
            return jsonify({"error": "Full name must be between 2 and 120 characters."}), 400
        user.full_name = name

    if "bio" in data:
        user.bio = (data.get("bio") or "").strip()[:500]

    if "avatar_color" in data:
        color = (data.get("avatar_color") or "").strip()
        if color.startswith("#") and len(color) in (4, 7):
            user.avatar_color = color

    if "theme_preference" in data:
        theme = (data.get("theme_preference") or "").strip().lower()
        if theme in ("dark", "light"):
            user.theme_preference = theme

    if "notification_preferences" in data and isinstance(data["notification_preferences"], dict):
        prefs = dict(user.notification_preferences or {})
        for k in ("daily_challenge", "contests", "achievements", "friend_activity", "announcements"):
            if k in data["notification_preferences"]:
                prefs[k] = bool(data["notification_preferences"][k])
        user.notification_preferences = prefs

    if "preferred_language" in data:
        lang = Language.query.filter_by(slug=(data["preferred_language"] or "").strip().lower(), is_enabled=True).first()
        if not lang:
            return jsonify({"error": "Invalid preferred language."}), 400
        user.preferred_language_id = lang.id
        existing = UserLanguage.query.filter_by(user_id=user.id, language_id=lang.id).first()
        if not existing:
            db.session.add(UserLanguage(user_id=user.id, language_id=lang.id, is_primary=True))
        for ul in user.user_languages:
            ul.is_primary = ul.language_id == lang.id

    if "additional_languages" in data and isinstance(data["additional_languages"], list):
        wanted_slugs = {str(s).strip().lower() for s in data["additional_languages"]}
        if user.preferred_language:
            wanted_slugs.add(user.preferred_language.slug)
        langs = Language.query.filter(Language.slug.in_(wanted_slugs), Language.is_enabled.is_(True)).all()
        wanted_ids = {l.id for l in langs}
        # Remove unselected non-primary languages
        for ul in list(user.user_languages):
            if ul.language_id not in wanted_ids and ul.language_id != user.preferred_language_id:
                db.session.delete(ul)
        existing_ids = {ul.language_id for ul in user.user_languages}
        for lid in wanted_ids:
            if lid not in existing_ids:
                db.session.add(
                    UserLanguage(
                        user_id=user.id,
                        language_id=lid,
                        is_primary=(lid == user.preferred_language_id),
                    )
                )

    db.session.commit()
    langs = [ul.language.to_dict() for ul in user.user_languages if ul.language]
    return jsonify(
        {
            "message": "Settings updated successfully.",
            "user": user.to_public_dict(include_email=True),
            "languages": langs,
        }
    )


@student_api.post("/settings/change-password")
@login_required()
def change_password():
    user = g.current_user
    data = request.get_json(silent=True) or {}
    current_pw = data.get("current_password") or ""
    new_pw = data.get("new_password") or ""
    confirm_pw = data.get("confirm_password") or ""

    if not verify_password(user.password_hash, current_pw):
        return jsonify({"error": "Current password is incorrect."}), 400
    if new_pw != confirm_pw:
        return jsonify({"error": "New passwords do not match."}), 400
    ok_pw, pw_err = validate_password_strength(new_pw)
    if not ok_pw:
        return jsonify({"error": pw_err}), 400

    user.password_hash = hash_password(new_pw)
    db.session.commit()
    current_sid = g.current_session.id if g.current_session else None
    revoke_all_user_sessions(user.id, except_session_id=current_sid)
    return jsonify({"message": "Password changed successfully."})


@student_api.get("/settings/sessions")
@login_required()
def list_sessions():
    sessions = (
        UserSession.query.filter_by(user_id=g.current_user.id, revoked_at=None)
        .order_by(UserSession.created_at.desc())
        .all()
    )
    cur_id = g.current_session.id if g.current_session else None
    return jsonify(
        {
            "sessions": [
                {
                    "id": s.id,
                    "ip_address": s.ip_address,
                    "user_agent": s.user_agent,
                    "created_at": s.created_at.isoformat(),
                    "expires_at": s.expires_at.isoformat(),
                    "is_current": s.id == cur_id,
                }
                for s in sessions
                if s.is_valid
            ]
        }
    )


@student_api.delete("/settings/sessions/<int:session_id>")
@login_required()
def revoke_session_by_id(session_id: int):
    sess = UserSession.query.filter_by(id=session_id, user_id=g.current_user.id).first()
    if not sess:
        return jsonify({"error": "Session not found."}), 404
    from app.models.user import utcnow

    sess.revoked_at = utcnow()
    db.session.commit()
    return jsonify({"message": "Session revoked."})
