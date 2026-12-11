from flask import Blueprint, g, jsonify, request

from app.auth.security import login_required
from app.compiler.service import compare_outputs, run_code
from app.extensions import db, limiter
from app.models.language import Language
from app.models.learning import Lesson, LessonProgress
from app.models.user import utcnow
from app.services.notification_service import record_activity
from app.services.xp_service import award_xp

learn_api = Blueprint("learn_api", __name__, url_prefix="/api/learn")


@learn_api.get("")
@login_required()
def list_lessons():
    user = g.current_user
    lang_slug = (request.args.get("language") or "python").strip().lower()
    language = Language.query.filter_by(slug=lang_slug).first()

    q = Lesson.query.filter_by(is_published=True)
    if language:
        q = q.filter_by(language_id=language.id)
    lessons = q.order_by(Lesson.module_number.asc(), Lesson.id.asc()).all()

    progress_map = {
        lp.lesson_id: lp
        for lp in LessonProgress.query.filter_by(user_id=user.id).all()
    }

    items = []
    completed_count = 0
    continue_slug = None
    for lesson in lessons:
        pr = progress_map.get(lesson.id)
        status = pr.status if pr else "not_started"
        if status == "completed":
            completed_count += 1
        elif continue_slug is None:
            continue_slug = lesson.slug

        d = lesson.to_dict(include_content=False)
        d["progress_status"] = status
        d["quiz_passed"] = pr.quiz_passed if pr else False
        d["practice_passed"] = pr.practice_passed if pr else False
        items.append(d)

    if not continue_slug and items:
        continue_slug = items[-1]["slug"]

    langs = Language.query.filter_by(is_enabled=True).order_by(Language.sort_order).all()
    return jsonify(
        {
            "lessons": items,
            "completed_count": completed_count,
            "total_count": len(items),
            "continue_slug": continue_slug,
            "languages": [l.to_dict() for l in langs],
            "active_language": language.slug if language else lang_slug,
        }
    )


@learn_api.get("/<slug>")
@login_required()
def get_lesson_detail(slug: str):
    user = g.current_user
    lesson = Lesson.query.filter_by(slug=slug).first()
    if not lesson or (not lesson.is_published and not user.is_admin_or_host):
        return jsonify({"error": "Lesson not found."}), 404

    pr = LessonProgress.query.filter_by(user_id=user.id, lesson_id=lesson.id).first()
    if not pr:
        pr = LessonProgress(
            user_id=user.id,
            lesson_id=lesson.id,
            status="in_progress",
            last_code=lesson.practice_starter_code or "",
        )
        db.session.add(pr)
        db.session.commit()

    siblings = (
        Lesson.query.filter_by(language_id=lesson.language_id, is_published=True)
        .order_by(Lesson.module_number.asc(), Lesson.id.asc())
        .all()
    )
    prev_slug = None
    next_slug = None
    for idx, s in enumerate(siblings):
        if s.id == lesson.id:
            if idx > 0:
                prev_slug = siblings[idx - 1].slug
            if idx + 1 < len(siblings):
                next_slug = siblings[idx + 1].slug
            break

    data = lesson.to_dict(include_content=True, hide_quiz_answers=True)
    data["progress"] = {
        "status": pr.status,
        "quiz_passed": pr.quiz_passed,
        "practice_passed": pr.practice_passed,
        "last_code": pr.last_code or lesson.practice_starter_code,
    }
    data["prev_slug"] = prev_slug
    data["next_slug"] = next_slug
    return jsonify({"lesson": data})


@learn_api.post("/<slug>/run-practice")
@login_required()
@limiter.limit("30 per minute")
def run_lesson_practice(slug: str):
    user = g.current_user
    lesson = Lesson.query.filter_by(slug=slug, is_published=True).first()
    if not lesson:
        return jsonify({"error": "Lesson not found."}), 404

    data = request.get_json(silent=True) or {}
    code = data.get("code") or ""
    stdin = data.get("stdin") or ""
    if not code.strip():
        return jsonify({"error": "Write some code to run."}), 400

    pr = LessonProgress.query.filter_by(user_id=user.id, lesson_id=lesson.id).first()
    if pr:
        pr.last_code = code
        db.session.commit()

    res = run_code(language=lesson.language, code=code, stdin=stdin)
    return jsonify(
        {
            "status": res.status,
            "stdout": res.stdout,
            "stderr": res.stderr,
            "compile_output": res.compile_output,
            "time_ms": res.time_ms,
            "error_detail": res.error_detail,
            "execution_engine": res.engine,
        }
    )


@learn_api.post("/<slug>/check-practice")
@login_required()
@limiter.limit("30 per minute")
def check_lesson_practice(slug: str):
    user = g.current_user
    lesson = Lesson.query.filter_by(slug=slug, is_published=True).first()
    if not lesson:
        return jsonify({"error": "Lesson not found."}), 404

    data = request.get_json(silent=True) or {}
    code = data.get("code") or ""
    if not code.strip():
        return jsonify({"error": "Please write code before checking."}), 400

    res = run_code(language=lesson.language, code=code, stdin="")
    passed = res.status == "completed" and compare_outputs(res.stdout, lesson.practice_expected_output or "")

    pr = LessonProgress.query.filter_by(user_id=user.id, lesson_id=lesson.id).first()
    if not pr:
        pr = LessonProgress(user_id=user.id, lesson_id=lesson.id, status="in_progress")
        db.session.add(pr)
    pr.last_code = code
    if passed:
        pr.practice_passed = True
    db.session.commit()

    return jsonify(
        {
            "passed": passed,
            "status": res.status,
            "stdout": res.stdout,
            "expected_output": lesson.practice_expected_output,
            "stderr": res.stderr or res.compile_output,
            "error_detail": res.error_detail,
        }
    )


@learn_api.post("/<slug>/submit-quiz")
@login_required()
def submit_lesson_quiz(slug: str):
    user = g.current_user
    lesson = Lesson.query.filter_by(slug=slug, is_published=True).first()
    if not lesson:
        return jsonify({"error": "Lesson not found."}), 404

    data = request.get_json(silent=True) or {}
    answers = data.get("answers") or []
    questions = lesson.quiz_json or []
    if not questions:
        return jsonify({"passed": True, "score": 0, "total": 0, "feedback": []})

    feedback = []
    correct_count = 0
    for idx, q in enumerate(questions):
        chosen = answers[idx] if idx < len(answers) else None
        correct_idx = q.get("correct_index", 0)
        is_correct = chosen is not None and int(chosen) == int(correct_idx)
        if is_correct:
            correct_count += 1
        feedback.append(
            {
                "index": idx,
                "correct": is_correct,
                "correct_index": correct_idx,
                "explanation": q.get("explanation", ""),
            }
        )

    passed = correct_count == len(questions)
    pr = LessonProgress.query.filter_by(user_id=user.id, lesson_id=lesson.id).first()
    if not pr:
        pr = LessonProgress(user_id=user.id, lesson_id=lesson.id, status="in_progress")
        db.session.add(pr)
    if passed:
        pr.quiz_passed = True
    db.session.commit()

    return jsonify(
        {
            "passed": passed,
            "score": correct_count,
            "total": len(questions),
            "feedback": feedback,
        }
    )


@learn_api.post("/<slug>/complete")
@login_required()
def complete_lesson(slug: str):
    user = g.current_user
    lesson = Lesson.query.filter_by(slug=slug, is_published=True).first()
    if not lesson:
        return jsonify({"error": "Lesson not found."}), 404

    pr = LessonProgress.query.filter_by(user_id=user.id, lesson_id=lesson.id).first()
    if not pr:
        pr = LessonProgress(user_id=user.id, lesson_id=lesson.id)
        db.session.add(pr)

    already_completed = pr.status == "completed"
    pr.status = "completed"
    if not pr.completed_at:
        pr.completed_at = utcnow()
    db.session.commit()

    xp_awarded = 0
    if lesson.xp_reward > 0:
        awarded, _ = award_xp(
            user=user,
            amount=lesson.xp_reward,
            source_type="lesson",
            source_id=lesson.id,
            description=f"Completed module: {lesson.title}",
        )
        if awarded:
            xp_awarded = lesson.xp_reward

    if not already_completed:
        record_activity(
            user_id=user.id,
            activity_type="lesson_completed",
            title=f"{user.full_name} completed {lesson.title}",
            description=f"Module {lesson.module_number} • +{xp_awarded} XP",
            link=f"/learn/{lesson.slug}",
        )

    return jsonify(
        {
            "message": "Lesson marked as completed.",
            "xp_awarded": xp_awarded,
            "total_xp": user.total_xp,
            "status": pr.status,
        }
    )
