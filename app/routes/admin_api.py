import json
import secrets
from datetime import datetime, timedelta, timezone

from flask import Blueprint, Response, g, jsonify, request
from sqlalchemy import func

from app.auth.email_service import get_app_base_url
from app.auth.security import create_auth_token, require_roles, revoke_all_user_sessions
from app.compiler.judge0 import Judge0Executor
from app.compiler.local_sandbox import get_available_local_languages
from app.compiler.service import evaluate_submission, get_active_compiler_mode
from app.extensions import db
from app.models.contest import Contest, ContestParticipant, ContestProblem, ContestSubmission
from app.models.language import Language
from app.models.learning import Lesson
from app.models.problem import (
    HiddenTestCase,
    Problem,
    ProblemCategory,
    PublicTestCase,
    ReferenceSolution,
)
from app.models.submission import DailyChallenge, Submission
from app.models.user import Invitation, PlatformSetting, Role, User, utcnow
from app.services.notification_service import broadcast_notification, create_notification
from app.services.problem_service import (
    commit_import_records,
    ensure_unique_problem_slug,
    export_problems_json,
    get_csv_template,
    get_json_template,
    parse_bulk_import,
    save_problem_from_payload,
    slugify,
    validate_bulk_records,
)

admin_api = Blueprint("admin_api", __name__, url_prefix="/api/admin")


def _parse_iso_dt(raw: str) -> datetime:
    val = (raw or "").strip()
    if val.endswith("Z"):
        val = val[:-1]
    dt = datetime.fromisoformat(val)
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


# ---------------------------------------------------------------------------
# Overview & Analytics
# ---------------------------------------------------------------------------
@admin_api.get("/overview")
@require_roles("HOST", "ADMIN")
def admin_overview():
    total_students = User.query.join(Role).filter(Role.name == "STUDENT").count()
    pending_students = User.query.filter_by(status="pending_approval").count()
    suspended_students = User.query.filter_by(status="suspended").count()

    pub_problems = Problem.query.filter_by(status="published").count()
    draft_problems = Problem.query.filter_by(status="draft").count()
    archived_problems = Problem.query.filter_by(status="archived").count()

    today_start = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    subs_today = Submission.query.filter(Submission.created_at >= today_start).count()
    total_subs = Submission.query.count()
    accepted_subs = Submission.query.filter_by(status="accepted").count()

    contests = Contest.query.all()
    active_contests = sum(1 for c in contests if c.computed_status == "active")
    upcoming_contests = sum(1 for c in contests if c.computed_status == "upcoming")

    lessons_count = Lesson.query.filter_by(is_published=True).count()
    recent_subs = Submission.query.order_by(Submission.created_at.desc()).limit(8).all()

    return jsonify(
        {
            "stats": {
                "total_students": total_students,
                "pending_approvals": pending_students,
                "suspended_students": suspended_students,
                "published_problems": pub_problems,
                "draft_problems": draft_problems,
                "archived_problems": archived_problems,
                "submissions_today": subs_today,
                "total_submissions": total_subs,
                "acceptance_rate": round((accepted_subs / total_subs) * 100) if total_subs else 0,
                "active_contests": active_contests,
                "upcoming_contests": upcoming_contests,
                "published_lessons": lessons_count,
            },
            "recent_submissions": [
                {
                    "id": s.id,
                    "user_name": s.user.full_name if s.user else "Unknown",
                    "problem_title": s.problem.title if s.problem else "Unknown",
                    "status": s.status,
                    "created_at": s.created_at.isoformat(),
                }
                for s in recent_subs
            ],
        }
    )


@admin_api.get("/analytics")
@require_roles("HOST", "ADMIN")
def admin_analytics():
    # Verdict breakdown
    verdict_rows = db.session.query(Submission.status, func.count(Submission.id)).group_by(Submission.status).all()
    verdicts = {status: int(cnt) for status, cnt in verdict_rows}

    # Last 14 days submissions timeseries
    today = utcnow().date()
    days = [today - timedelta(days=i) for i in range(13, -1, -1)]
    cutoff = datetime.combine(days[0], datetime.min.time())
    recent_subs = Submission.query.filter(Submission.created_at >= cutoff).all()

    daily_total = {d.isoformat(): 0 for d in days}
    daily_accept = {d.isoformat(): 0 for d in days}
    for s in recent_subs:
        key = s.created_at.date().isoformat()
        if key in daily_total:
            daily_total[key] += 1
            if s.status == "accepted":
                daily_accept[key] += 1

    # Difficulty counts
    diff_rows = (
        db.session.query(Problem.difficulty, func.count(Problem.id))
        .filter(Problem.status == "published")
        .group_by(Problem.difficulty)
        .all()
    )
    difficulty_counts = {d: int(c) for d, c in diff_rows}

    # Top active problems
    popular_rows = (
        db.session.query(
            Problem.title,
            Problem.slug,
            Problem.difficulty,
            func.count(Submission.id).label("attempts"),
        )
        .join(Submission, Submission.problem_id == Problem.id)
        .group_by(Problem.id)
        .order_by(func.count(Submission.id).desc())
        .limit(8)
        .all()
    )

    return jsonify(
        {
            "verdicts": verdicts,
            "timeseries": {
                "labels": [d.isoformat() for d in days],
                "total": [daily_total[d.isoformat()] for d in days],
                "accepted": [daily_accept[d.isoformat()] for d in days],
            },
            "difficulty_counts": difficulty_counts,
            "popular_problems": [
                {"title": r.title, "slug": r.slug, "difficulty": r.difficulty, "attempts": int(r.attempts)}
                for r in popular_rows
            ],
        }
    )


# ---------------------------------------------------------------------------
# Problem Manager & Bulk Import / Export
# ---------------------------------------------------------------------------
@admin_api.get("/problems")
@require_roles("HOST", "ADMIN")
def admin_list_problems():
    status = (request.args.get("status") or "").strip().lower()
    difficulty = (request.args.get("difficulty") or "").strip().lower()
    search = (request.args.get("search") or "").strip().lower()

    q = Problem.query
    if status in ("draft", "published", "archived"):
        q = q.filter_by(status=status)
    if difficulty in ("easy", "medium", "hard"):
        q = q.filter_by(difficulty=difficulty)

    problems = q.order_by(Problem.updated_at.desc(), Problem.id.desc()).all()
    if search:
        problems = [
            p
            for p in problems
            if search in p.title.lower() or search in p.slug.lower() or (p.category and search in p.category.name.lower())
        ]

    return jsonify(
        {
            "problems": [
                {
                    **p.to_student_dict(include_details=False),
                    "status": p.status,
                    "public_cases_count": len(p.public_test_cases),
                    "hidden_cases_count": len(p.hidden_test_cases),
                    "has_reference_solution": len(p.reference_solutions) > 0,
                    "updated_at": p.updated_at.isoformat() if p.updated_at else None,
                }
                for p in problems
            ]
        }
    )


@admin_api.get("/problems/<int:problem_id>")
@require_roles("HOST", "ADMIN")
def admin_get_problem(problem_id: int):
    prob = db.session.get(Problem, problem_id)
    if not prob:
        return jsonify({"error": "Problem not found."}), 404
    return jsonify({"problem": prob.to_admin_dict()})


@admin_api.post("/problems")
@require_roles("HOST", "ADMIN")
def admin_create_problem():
    data = request.get_json(silent=True) or {}
    try:
        prob = save_problem_from_payload(data, author_id=g.current_user.id)
        return jsonify({"message": "Problem created.", "problem": prob.to_admin_dict()}), 201
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@admin_api.put("/problems/<int:problem_id>")
@require_roles("HOST", "ADMIN")
def admin_update_problem(problem_id: int):
    prob = db.session.get(Problem, problem_id)
    if not prob:
        return jsonify({"error": "Problem not found."}), 404
    data = request.get_json(silent=True) or {}
    try:
        updated = save_problem_from_payload(data, author_id=g.current_user.id, existing=prob)
        return jsonify({"message": "Problem updated.", "problem": updated.to_admin_dict()})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@admin_api.delete("/problems/<int:problem_id>")
@require_roles("HOST", "ADMIN")
def admin_delete_problem(problem_id: int):
    prob = db.session.get(Problem, problem_id)
    if not prob:
        return jsonify({"error": "Problem not found."}), 404
    db.session.delete(prob)
    db.session.commit()
    return jsonify({"message": "Problem deleted permanently."})


@admin_api.patch("/problems/<int:problem_id>/status")
@require_roles("HOST", "ADMIN")
def admin_update_problem_status(problem_id: int):
    prob = db.session.get(Problem, problem_id)
    if not prob:
        return jsonify({"error": "Problem not found."}), 404
    data = request.get_json(silent=True) or {}
    status = (data.get("status") or "").strip().lower()
    if status not in ("draft", "published", "archived"):
        return jsonify({"error": "Invalid status."}), 400
    prob.status = status
    db.session.commit()
    return jsonify({"message": f"Problem status changed to {status}.", "status": prob.status})


@admin_api.post("/problems/<int:problem_id>/duplicate")
@require_roles("HOST", "ADMIN")
def admin_duplicate_problem(problem_id: int):
    orig = db.session.get(Problem, problem_id)
    if not orig:
        return jsonify({"error": "Problem not found."}), 404

    new_slug = ensure_unique_problem_slug(f"{orig.slug}-copy")
    copy_prob = Problem(
        title=f"{orig.title} (Copy)"[:160],
        slug=new_slug,
        category_id=orig.category_id,
        language_id=orig.language_id,
        difficulty=orig.difficulty,
        xp_reward=orig.xp_reward,
        status="draft",
        case_study=orig.case_study,
        description=orig.description,
        input_format=orig.input_format,
        output_format=orig.output_format,
        constraints=orig.constraints,
        sample_input=orig.sample_input,
        sample_output=orig.sample_output,
        explanation=orig.explanation,
        hints_json=list(orig.hints_json or []),
        starter_code=orig.starter_code,
        time_limit=orig.time_limit,
        memory_limit_kb=orig.memory_limit_kb,
        author_id=g.current_user.id,
        tags=list(orig.tags),
    )
    for tc in orig.public_test_cases:
        copy_prob.public_test_cases.append(
            PublicTestCase(
                input_data=tc.input_data,
                expected_output=tc.expected_output,
                explanation=tc.explanation,
                sort_order=tc.sort_order,
                time_limit=tc.time_limit,
                memory_limit_kb=tc.memory_limit_kb,
            )
        )
    for tc in orig.hidden_test_cases:
        copy_prob.hidden_test_cases.append(
            HiddenTestCase(
                input_data=tc.input_data,
                expected_output=tc.expected_output,
                weight=tc.weight,
                sort_order=tc.sort_order,
                time_limit=tc.time_limit,
                memory_limit_kb=tc.memory_limit_kb,
            )
        )
    for rs in orig.reference_solutions:
        copy_prob.reference_solutions.append(
            ReferenceSolution(language_id=rs.language_id, code=rs.code, explanation=rs.explanation)
        )

    db.session.add(copy_prob)
    db.session.commit()
    return jsonify({"message": "Problem duplicated as draft.", "problem": copy_prob.to_admin_dict()}), 201


@admin_api.post("/problems/categories")
@require_roles("HOST", "ADMIN")
def admin_create_category():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Category name is required."}), 400
    slug = slugify(name)
    if ProblemCategory.query.filter((ProblemCategory.slug == slug) | (ProblemCategory.name == name)).first():
        return jsonify({"error": "Category already exists."}), 409
    cat = ProblemCategory(
        name=name[:80],
        slug=slug[:64],
        description=(data.get("description") or "").strip()[:255],
        sort_order=ProblemCategory.query.count() + 1,
    )
    db.session.add(cat)
    db.session.commit()
    return jsonify({"message": "Category created.", "category": cat.to_dict()}), 201


@admin_api.post("/problems/<int:problem_id>/test-reference")
@require_roles("HOST", "ADMIN")
def admin_test_reference_solution(problem_id: int):
    prob = db.session.get(Problem, problem_id)
    if not prob:
        return jsonify({"error": "Problem not found."}), 404

    data = request.get_json(silent=True) or {}
    code = data.get("code")
    if not code and prob.reference_solutions:
        code = prob.reference_solutions[0].code
    if not code:
        return jsonify({"error": "No reference solution code provided."}), 400

    res = evaluate_submission(
        language=prob.language,
        code=code,
        public_cases=prob.public_test_cases,
        hidden_cases=prob.hidden_test_cases,
        default_time_limit=prob.time_limit,
        default_memory_kb=prob.memory_limit_kb,
    )
    return jsonify({"evaluation": res})


@admin_api.get("/problems/import/template")
@require_roles("HOST", "ADMIN")
def admin_import_template():
    fmt = (request.args.get("format") or "json").strip().lower()
    if fmt == "csv":
        return Response(
            get_csv_template(),
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=codexing_problems_template.csv"},
        )
    return Response(
        get_json_template(),
        mimetype="application/json",
        headers={"Content-Disposition": "attachment; filename=codexing_problems_template.json"},
    )


@admin_api.post("/problems/import/preview")
@require_roles("HOST", "ADMIN")
def admin_import_preview():
    data = request.get_json(silent=True) or {}
    fmt = (data.get("format") or "json").strip().lower()
    content = data.get("content") or ""
    if not content.strip():
        return jsonify({"error": "Please provide JSON or CSV content to validate."}), 400
    try:
        records = parse_bulk_import(fmt, content)
        preview = validate_bulk_records(records)
        return jsonify({"preview": preview})
    except Exception as exc:
        return jsonify({"error": f"Import parse error: {exc}"}), 400


@admin_api.post("/problems/import/commit")
@require_roles("HOST", "ADMIN")
def admin_import_commit():
    data = request.get_json(silent=True) or {}
    records = data.get("records")
    if records is None and data.get("content"):
        try:
            records = parse_bulk_import(data.get("format") or "json", data.get("content") or "")
        except Exception as exc:
            return jsonify({"error": f"Import parse error: {exc}"}), 400
    if not isinstance(records, list) or not records:
        return jsonify({"error": "No problem records to import."}), 400

    result = commit_import_records(records, author_id=g.current_user.id)
    return jsonify({"message": f"Imported {result['imported_count']} problems.", "result": result}), 201


@admin_api.get("/problems/export")
@require_roles("HOST", "ADMIN")
def admin_export_problems():
    raw_ids = request.args.get("ids") or ""
    ids = [int(x) for x in raw_ids.split(",") if x.strip().isdigit()] if raw_ids else None
    payload = {"exported_at": utcnow().isoformat() + "Z", "problems": export_problems_json(ids)}
    return Response(
        json.dumps(payload, indent=2),
        mimetype="application/json",
        headers={"Content-Disposition": "attachment; filename=codexing_problems_export.json"},
    )


# ---------------------------------------------------------------------------
# Test Case Manager
# ---------------------------------------------------------------------------
@admin_api.post("/problems/<int:problem_id>/test-cases")
@require_roles("HOST", "ADMIN")
def admin_add_test_case(problem_id: int):
    prob = db.session.get(Problem, problem_id)
    if not prob:
        return jsonify({"error": "Problem not found."}), 404
    data = request.get_json(silent=True) or {}
    tc_type = (data.get("type") or "public").strip().lower()
    expected = data.get("expected_output")
    if expected is None or str(expected) == "":
        return jsonify({"error": "Expected output is required."}), 400

    if tc_type == "hidden":
        tc = HiddenTestCase(
            problem_id=prob.id,
            input_data=str(data.get("input_data", "")),
            expected_output=str(expected),
            weight=int(data.get("weight") or 1),
            sort_order=len(prob.hidden_test_cases) + 1,
            time_limit=float(data["time_limit"]) if data.get("time_limit") else None,
            memory_limit_kb=int(data["memory_limit_kb"]) if data.get("memory_limit_kb") else None,
        )
    else:
        tc = PublicTestCase(
            problem_id=prob.id,
            input_data=str(data.get("input_data", "")),
            expected_output=str(expected),
            explanation=str(data.get("explanation", "")),
            sort_order=len(prob.public_test_cases) + 1,
            time_limit=float(data["time_limit"]) if data.get("time_limit") else None,
            memory_limit_kb=int(data["memory_limit_kb"]) if data.get("memory_limit_kb") else None,
        )
    db.session.add(tc)
    db.session.commit()
    return jsonify({"message": "Test case added.", "test_case": tc.to_dict(), "type": tc_type}), 201


@admin_api.put("/test-cases/<tc_type>/<int:tc_id>")
@require_roles("HOST", "ADMIN")
def admin_update_test_case(tc_type: str, tc_id: int):
    model = HiddenTestCase if tc_type == "hidden" else PublicTestCase
    tc = db.session.get(model, tc_id)
    if not tc:
        return jsonify({"error": "Test case not found."}), 404
    data = request.get_json(silent=True) or {}
    if "input_data" in data:
        tc.input_data = str(data["input_data"])
    if "expected_output" in data and str(data["expected_output"]) != "":
        tc.expected_output = str(data["expected_output"])
    if tc_type == "public" and "explanation" in data:
        tc.explanation = str(data["explanation"])
    if tc_type == "hidden" and "weight" in data:
        tc.weight = int(data["weight"] or 1)
    if "time_limit" in data:
        tc.time_limit = float(data["time_limit"]) if data["time_limit"] else None
    if "memory_limit_kb" in data:
        tc.memory_limit_kb = int(data["memory_limit_kb"]) if data["memory_limit_kb"] else None
    db.session.commit()
    return jsonify({"message": "Test case updated.", "test_case": tc.to_dict()})


@admin_api.delete("/test-cases/<tc_type>/<int:tc_id>")
@require_roles("HOST", "ADMIN")
def admin_delete_test_case(tc_type: str, tc_id: int):
    model = HiddenTestCase if tc_type == "hidden" else PublicTestCase
    tc = db.session.get(model, tc_id)
    if not tc:
        return jsonify({"error": "Test case not found."}), 404
    db.session.delete(tc)
    db.session.commit()
    return jsonify({"message": "Test case deleted."})


# ---------------------------------------------------------------------------
# Learning Content Manager
# ---------------------------------------------------------------------------
def _sync_language_curriculum(language_id: int | None) -> None:
    if not language_id:
        return
    lang = db.session.get(Language, language_id)
    if lang:
        lang.has_curriculum = Lesson.query.filter_by(language_id=lang.id, is_published=True).count() > 0


@admin_api.get("/learn")
@require_roles("HOST", "ADMIN")
def admin_list_lessons():
    q = Lesson.query
    lang_slug = (request.args.get("language") or "").strip().lower()
    if lang_slug:
        lang = Language.query.filter_by(slug=slugify(lang_slug)).first()
        if not lang:
            return jsonify({"lessons": []})
        q = q.filter_by(language_id=lang.id)
    lessons = q.order_by(Lesson.language_id, Lesson.module_number, Lesson.id).all()
    return jsonify({"lessons": [l.to_dict(include_content=True, hide_quiz_answers=False) for l in lessons]})


@admin_api.post("/learn")
@require_roles("HOST", "ADMIN")
def admin_create_lesson():
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"error": "Lesson title is required."}), 400
    lang = Language.query.filter_by(slug=slugify(data.get("language") or "python")).first()
    if not lang:
        return jsonify({"error": "Invalid language."}), 400

    base_slug = slugify(data.get("slug") or f"{lang.slug}-{title}" if lang.slug != "python" else title)
    slug = base_slug
    i = 2
    while Lesson.query.filter_by(slug=slug).first():
        slug = f"{base_slug}-{i}"
        i += 1

    lang_count = Lesson.query.filter_by(language_id=lang.id).count()
    lesson = Lesson(
        language_id=lang.id,
        module_number=int(data.get("module_number") or (lang_count + 1)),
        slug=slug,
        title=title[:160],
        summary=(data.get("summary") or "").strip()[:255],
        explanation_markdown=data.get("explanation_markdown") or "",
        examples_json=data.get("examples") if isinstance(data.get("examples"), list) else [],
        breakdown_json=data.get("breakdown") if isinstance(data.get("breakdown"), list) else [],
        common_mistakes_json=data.get("common_mistakes") if isinstance(data.get("common_mistakes"), list) else [],
        quiz_json=data.get("quiz") if isinstance(data.get("quiz"), list) else [],
        practice_prompt=data.get("practice_prompt") or "",
        practice_starter_code=data.get("practice_starter_code") or "",
        practice_expected_output=data.get("practice_expected_output") or "",
        linked_problem_id=int(data["linked_problem_id"]) if data.get("linked_problem_id") else None,
        xp_reward=int(data.get("xp_reward") or 5),
        is_published=bool(data.get("is_published", True)),
    )
    db.session.add(lesson)
    db.session.flush()
    _sync_language_curriculum(lang.id)
    db.session.commit()
    return jsonify({"message": "Lesson created.", "lesson": lesson.to_dict(include_content=True, hide_quiz_answers=False)}), 201


@admin_api.put("/learn/<int:lesson_id>")
@require_roles("HOST", "ADMIN")
def admin_update_lesson(lesson_id: int):
    lesson = db.session.get(Lesson, lesson_id)
    if not lesson:
        return jsonify({"error": "Lesson not found."}), 404
    data = request.get_json(silent=True) or {}
    old_lang_id = lesson.language_id
    if "language" in data and data["language"]:
        new_lang = Language.query.filter_by(slug=slugify(data["language"])).first()
        if not new_lang:
            return jsonify({"error": "Invalid language."}), 400
        lesson.language_id = new_lang.id

    for field in (
        "title",
        "summary",
        "explanation_markdown",
        "practice_prompt",
        "practice_starter_code",
        "practice_expected_output",
    ):
        if field in data:
            setattr(lesson, field, data[field])
    if "module_number" in data:
        lesson.module_number = int(data["module_number"])
    if "xp_reward" in data:
        lesson.xp_reward = int(data["xp_reward"])
    if "is_published" in data:
        lesson.is_published = bool(data["is_published"])
    if "examples" in data and isinstance(data["examples"], list):
        lesson.examples_json = data["examples"]
    if "breakdown" in data and isinstance(data["breakdown"], list):
        lesson.breakdown_json = data["breakdown"]
    if "common_mistakes" in data and isinstance(data["common_mistakes"], list):
        lesson.common_mistakes_json = data["common_mistakes"]
    if "quiz" in data and isinstance(data["quiz"], list):
        lesson.quiz_json = data["quiz"]
    if "linked_problem_id" in data:
        lesson.linked_problem_id = int(data["linked_problem_id"]) if data["linked_problem_id"] else None
    db.session.flush()
    _sync_language_curriculum(old_lang_id)
    if lesson.language_id != old_lang_id:
        _sync_language_curriculum(lesson.language_id)
    db.session.commit()
    return jsonify({"message": "Lesson updated.", "lesson": lesson.to_dict(include_content=True, hide_quiz_answers=False)})


@admin_api.delete("/learn/<int:lesson_id>")
@require_roles("HOST", "ADMIN")
def admin_delete_lesson(lesson_id: int):
    lesson = db.session.get(Lesson, lesson_id)
    if not lesson:
        return jsonify({"error": "Lesson not found."}), 404
    lang_id = lesson.language_id
    db.session.delete(lesson)
    db.session.flush()
    _sync_language_curriculum(lang_id)
    db.session.commit()
    return jsonify({"message": "Lesson deleted."})


# ---------------------------------------------------------------------------
# Student Management, Invitations & Role Access Control
# ---------------------------------------------------------------------------
@admin_api.get("/students")
@require_roles("HOST", "ADMIN")
def admin_list_students():
    search = (request.args.get("search") or "").strip().lower()
    status = (request.args.get("status") or "").strip().lower()
    role_filter = (request.args.get("role") or "").strip().upper()

    q = User.query
    if status in ("active", "pending_approval", "pending_verification", "suspended"):
        q = q.filter_by(status=status)

    users = q.order_by(User.created_at.desc()).all()
    if role_filter in ("HOST", "ADMIN", "STUDENT"):
        users = [u for u in users if u.role_name == role_filter]
    if search:
        users = [u for u in users if search in u.full_name.lower() or search in u.email.lower()]

    solved_rows = (
        db.session.query(Submission.user_id, func.count(func.distinct(Submission.problem_id)))
        .filter(Submission.status == "accepted")
        .group_by(Submission.user_id)
        .all()
    )
    solved_map = {uid: int(cnt) for uid, cnt in solved_rows}

    return jsonify(
        {
            "students": [
                {
                    **u.to_public_dict(include_email=True),
                    "problems_solved": solved_map.get(u.id, 0),
                    "invited_by_code": u.invited_by_code,
                    "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
                }
                for u in users
            ]
        }
    )


@admin_api.patch("/students/<int:user_id>/status")
@require_roles("HOST", "ADMIN")
def admin_update_student_status(user_id: int):
    target = db.session.get(User, user_id)
    if not target:
        return jsonify({"error": "User not found."}), 404
    if target.id == g.current_user.id:
        return jsonify({"error": "You cannot suspend or deactivate your own account."}), 400
    if target.is_host and not g.current_user.is_host:
        return jsonify({"error": "Only a HOST can modify another HOST."}), 403

    data = request.get_json(silent=True) or {}
    new_status = (data.get("status") or "").strip().lower()
    if new_status not in ("active", "suspended"):
        return jsonify({"error": "Status must be 'active' or 'suspended'."}), 400

    target.status = new_status
    if new_status == "active" and not target.email_verified:
        target.email_verified = True
        target.email_verified_at = utcnow()
    db.session.commit()

    if new_status == "suspended":
        revoke_all_user_sessions(target.id)
    elif new_status == "active":
        create_notification(
            target.id,
            "admin_announcement",
            "Account Approved",
            "Your Codexing account is now active. Welcome aboard!",
            "/dashboard",
        )

    return jsonify({"message": f"User status updated to {new_status}.", "status": target.status})


@admin_api.patch("/students/<int:user_id>/role")
@require_roles("HOST")  # Strictly HOST only!
def host_update_user_role(user_id: int):
    target = db.session.get(User, user_id)
    if not target:
        return jsonify({"error": "User not found."}), 404
    if target.id == g.current_user.id:
        return jsonify({"error": "Cannot demote yourself from HOST while logged in."}), 400

    data = request.get_json(silent=True) or {}
    role_name = (data.get("role") or "").strip().upper()
    if role_name not in ("STUDENT", "ADMIN", "HOST"):
        return jsonify({"error": "Role must be STUDENT, ADMIN, or HOST."}), 400

    role = Role.query.filter_by(name=role_name).first()
    if not role:
        return jsonify({"error": "Role not found."}), 404

    target.role_id = role.id
    db.session.commit()
    return jsonify({"message": f"Updated {target.full_name}'s role to {role_name}.", "role": role_name})


@admin_api.post("/students/<int:user_id>/reset-link")
@require_roles("HOST", "ADMIN")
def admin_generate_password_reset_link(user_id: int):
    target = db.session.get(User, user_id)
    if not target:
        return jsonify({"error": "User not found."}), 404
    if target.is_host and not g.current_user.is_host:
        return jsonify({"error": "Only a HOST can generate a reset link for a HOST account."}), 403
    if target.status == "suspended":
        return jsonify({"error": "Cannot issue reset link for a suspended account."}), 400

    raw_token = create_auth_token(target, "password_reset", expires_minutes=60)
    reset_url = f"{get_app_base_url()}/reset-password?token={raw_token}"
    return jsonify({"message": f"One-time reset link created for {target.full_name} (valid 60 mins).", "reset_url": reset_url})


@admin_api.get("/invitations")
@require_roles("HOST", "ADMIN")
def admin_list_invitations():
    invites = Invitation.query.order_by(Invitation.created_at.desc()).all()
    return jsonify({"invitations": [inv.to_dict() for inv in invites]})


@admin_api.post("/invitations")
@require_roles("HOST", "ADMIN")
def admin_create_invitation():
    data = request.get_json(silent=True) or {}
    raw_code = (data.get("code") or "").strip().upper()
    if not raw_code:
        raw_code = f"CREW-{secrets.token_hex(3).upper()}"
    if Invitation.query.filter_by(code=raw_code).first():
        return jsonify({"error": "Invitation code already exists."}), 409

    max_uses = data.get("max_uses")
    max_uses_val = int(max_uses) if max_uses not in (None, "", 0, "0") else None
    expires_days = data.get("expires_days")
    expires_at = utcnow() + timedelta(days=int(expires_days)) if expires_days else None

    inv = Invitation(
        code=raw_code[:64],
        note=(data.get("note") or "").strip()[:255],
        created_by_id=g.current_user.id,
        max_uses=max_uses_val,
        expires_at=expires_at,
        is_active=True,
    )
    db.session.add(inv)
    db.session.commit()
    return jsonify({"message": "Invitation code created.", "invitation": inv.to_dict()}), 201


@admin_api.delete("/invitations/<int:invite_id>")
@require_roles("HOST", "ADMIN")
def admin_revoke_invitation(invite_id: int):
    inv = db.session.get(Invitation, invite_id)
    if not inv:
        return jsonify({"error": "Invitation not found."}), 404
    inv.is_active = False
    db.session.commit()
    return jsonify({"message": "Invitation revoked."})


# ---------------------------------------------------------------------------
# Contest Manager
# ---------------------------------------------------------------------------
@admin_api.get("/contests")
@require_roles("HOST", "ADMIN")
def admin_list_contests():
    contests = Contest.query.order_by(Contest.start_time.desc()).all()
    return jsonify({"contests": [c.to_dict(include_problems=True) for c in contests]})


@admin_api.post("/contests")
@require_roles("HOST", "ADMIN")
def admin_create_contest():
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"error": "Contest title is required."}), 400

    try:
        start_time = _parse_iso_dt(data.get("start_time"))
        end_time = _parse_iso_dt(data.get("end_time"))
    except Exception:
        return jsonify({"error": "Valid ISO start_time and end_time are required."}), 400

    if end_time <= start_time:
        return jsonify({"error": "Contest end_time must be after start_time."}), 400

    base_slug = slugify(data.get("slug") or title)
    slug = base_slug
    i = 2
    while Contest.query.filter_by(slug=slug).first():
        slug = f"{base_slug}-{i}"
        i += 1

    contest = Contest(
        title=title[:160],
        slug=slug,
        description=(data.get("description") or "").strip(),
        start_time=start_time,
        end_time=end_time,
        manual_status=data.get("manual_status") or None,
        created_by_id=g.current_user.id,
    )
    db.session.add(contest)
    db.session.flush()

    for idx, p_item in enumerate(data.get("problems") or [], start=1):
        pid = int(p_item["problem_id"]) if isinstance(p_item, dict) else int(p_item)
        pts = int(p_item.get("points", 100)) if isinstance(p_item, dict) else 100
        if db.session.get(Problem, pid):
            db.session.add(ContestProblem(contest_id=contest.id, problem_id=pid, points=pts, sort_order=idx))

    db.session.commit()
    if data.get("notify_students"):
        broadcast_notification(
            "contest_announced",
            f"New Contest: {contest.title}",
            f"Starts {contest.start_time.strftime('%Y-%m-%d %H:%M UTC')}",
            f"/contests/{contest.slug}",
        )
    return jsonify({"message": "Contest created.", "contest": contest.to_dict(include_problems=True)}), 201


@admin_api.put("/contests/<int:contest_id>")
@require_roles("HOST", "ADMIN")
def admin_update_contest(contest_id: int):
    contest = db.session.get(Contest, contest_id)
    if not contest:
        return jsonify({"error": "Contest not found."}), 404
    data = request.get_json(silent=True) or {}
    if "title" in data and str(data["title"]).strip():
        contest.title = str(data["title"]).strip()[:160]
    if "description" in data:
        contest.description = str(data["description"]).strip()
    if "start_time" in data:
        contest.start_time = _parse_iso_dt(data["start_time"])
    if "end_time" in data:
        contest.end_time = _parse_iso_dt(data["end_time"])
    if contest.end_time <= contest.start_time:
        return jsonify({"error": "end_time must be after start_time."}), 400
    if "manual_status" in data:
        ms = data["manual_status"]
        contest.manual_status = ms if ms in ("scheduled", "active", "ended") else None

    if "problems" in data and isinstance(data["problems"], list):
        contest.contest_problems.clear()
        db.session.flush()
        for idx, p_item in enumerate(data["problems"], start=1):
            pid = int(p_item["problem_id"]) if isinstance(p_item, dict) else int(p_item)
            pts = int(p_item.get("points", 100)) if isinstance(p_item, dict) else 100
            if db.session.get(Problem, pid):
                contest.contest_problems.append(ContestProblem(problem_id=pid, points=pts, sort_order=idx))

    db.session.commit()
    return jsonify({"message": "Contest updated.", "contest": contest.to_dict(include_problems=True)})


@admin_api.patch("/contests/<int:contest_id>/status")
@require_roles("HOST", "ADMIN")
def admin_contest_status_action(contest_id: int):
    contest = db.session.get(Contest, contest_id)
    if not contest:
        return jsonify({"error": "Contest not found."}), 404
    data = request.get_json(silent=True) or {}
    action = (data.get("action") or "").strip().lower()
    now = utcnow()
    if action == "start":
        contest.manual_status = "active"
        if contest.start_time > now:
            contest.start_time = now
        if contest.end_time <= now:
            contest.end_time = now + timedelta(hours=2)
    elif action == "end":
        contest.manual_status = "ended"
        if contest.end_time > now:
            contest.end_time = now
    elif action == "schedule":
        contest.manual_status = None
    else:
        return jsonify({"error": "Action must be start, end, or schedule."}), 400
    db.session.commit()
    return jsonify({"message": f"Contest updated ({contest.computed_status}).", "contest": contest.to_dict()})


@admin_api.delete("/contests/<int:contest_id>")
@require_roles("HOST", "ADMIN")
def admin_delete_contest(contest_id: int):
    contest = db.session.get(Contest, contest_id)
    if not contest:
        return jsonify({"error": "Contest not found."}), 404
    db.session.delete(contest)
    db.session.commit()
    return jsonify({"message": "Contest deleted."})


@admin_api.get("/contests/<int:contest_id>/participants")
@require_roles("HOST", "ADMIN")
def admin_contest_participants(contest_id: int):
    contest = db.session.get(Contest, contest_id)
    if not contest:
        return jsonify({"error": "Contest not found."}), 404
    parts = ContestParticipant.query.filter_by(contest_id=contest.id).all()
    return jsonify(
        {
            "participants": [
                {
                    "user_id": p.user_id,
                    "full_name": p.user.full_name if p.user else "Unknown",
                    "email": p.user.email if p.user else "",
                    "registered_at": p.registered_at.isoformat(),
                }
                for p in parts
            ]
        }
    )


# ---------------------------------------------------------------------------
# Admin Settings, Announcements & Compiler Health
# ---------------------------------------------------------------------------
@admin_api.get("/settings")
@require_roles("HOST", "ADMIN")
def admin_get_settings():
    rows = {r.key: r.value for r in PlatformSetting.query.all()}
    today = datetime.now(timezone.utc).date()
    dc = DailyChallenge.query.filter_by(challenge_date=today).first()
    return jsonify(
        {
            "settings": {
                "registration_mode": rows.get("registration_mode", "invite_or_approval"),
                "default_easy_xp": int(rows.get("default_easy_xp", "10")),
                "default_medium_xp": int(rows.get("default_medium_xp", "20")),
                "default_hard_xp": int(rows.get("default_hard_xp", "30")),
                "daily_bonus_xp": int(rows.get("daily_bonus_xp", "10")),
                "todays_daily_problem_id": dc.problem_id if dc else None,
            },
            "compiler_mode": get_active_compiler_mode(),
        }
    )


@admin_api.put("/settings")
@require_roles("HOST")  # Strictly HOST only for platform settings
def host_update_settings():
    data = request.get_json(silent=True) or {}
    allowed_keys = {
        "registration_mode",
        "default_easy_xp",
        "default_medium_xp",
        "default_hard_xp",
        "daily_bonus_xp",
    }
    for key in allowed_keys:
        if key in data:
            val = str(data[key]).strip()
            if key == "registration_mode" and val not in ("invite_only", "approval_required", "invite_or_approval", "open"):
                return jsonify({"error": "Invalid registration mode."}), 400
            row = db.session.get(PlatformSetting, key)
            if row:
                row.value = val
            else:
                db.session.add(PlatformSetting(key=key, value=val))

    if data.get("todays_daily_problem_id"):
        pid = int(data["todays_daily_problem_id"])
        prob = db.session.get(Problem, pid)
        if not prob:
            return jsonify({"error": "Daily challenge problem not found."}), 404
        today = datetime.now(timezone.utc).date()
        dc = DailyChallenge.query.filter_by(challenge_date=today).first()
        bonus = int(data.get("daily_bonus_xp") or 10)
        if dc:
            dc.problem_id = prob.id
            dc.bonus_xp = bonus
        else:
            db.session.add(DailyChallenge(challenge_date=today, problem_id=prob.id, bonus_xp=bonus, created_by_id=g.current_user.id))

    db.session.commit()
    return jsonify({"message": "Platform settings saved."})


@admin_api.post("/announcements")
@require_roles("HOST", "ADMIN")
def admin_broadcast_announcement():
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    message = (data.get("message") or "").strip()
    link = (data.get("link") or "/dashboard").strip()
    if not title or not message:
        return jsonify({"error": "Announcement title and message are required."}), 400
    sent_count = broadcast_notification("admin_announcement", title, message, link)
    return jsonify({"message": f"Announcement sent to {sent_count} active members."})


@admin_api.get("/compiler-health")
@require_roles("HOST", "ADMIN")
def admin_compiler_health():
    mode = get_active_compiler_mode()
    judge0_status = Judge0Executor().health_check()
    return jsonify({
        "active_mode": mode,
        "judge0": judge0_status,
        "local_runtimes": get_available_local_languages(),
    })
