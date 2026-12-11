from flask import Blueprint, g, jsonify, request
from sqlalchemy import func

from app.auth.security import login_required
from app.compiler.service import evaluate_submission, run_code
from app.extensions import db, limiter
from app.models.language import Language
from app.models.problem import Problem, ProblemCategory
from app.models.submission import Submission
from app.services.achievement_service import evaluate_and_unlock_achievements
from app.services.daily_service import check_and_award_daily_bonus
from app.services.notification_service import record_activity
from app.services.xp_service import (
    award_xp,
    get_attempted_problem_ids,
    get_solved_problem_ids,
    update_user_streak,
)

problems_api = Blueprint("problems_api", __name__, url_prefix="/api")


@problems_api.get("/problems/categories")
@login_required()
def list_categories():
    cats = ProblemCategory.query.order_by(ProblemCategory.sort_order, ProblemCategory.name).all()
    return jsonify({"categories": [c.to_dict() for c in cats]})


@problems_api.get("/problems")
@login_required()
def list_problems():
    user = g.current_user
    search = (request.args.get("search") or "").strip().lower()
    difficulty = (request.args.get("difficulty") or "").strip().lower()
    category_slug = (request.args.get("category") or "").strip().lower()
    language_slug = (request.args.get("language") or "").strip().lower()
    status_filter = (request.args.get("status") or "all").strip().lower()
    sort_by = (request.args.get("sort") or "default").strip().lower()

    q = Problem.query.filter_by(status="published")

    if difficulty in ("easy", "medium", "hard"):
        q = q.filter(Problem.difficulty == difficulty)
    if category_slug:
        cat = ProblemCategory.query.filter_by(slug=category_slug).first()
        if cat:
            q = q.filter(Problem.category_id == cat.id)
        else:
            return jsonify({"problems": []})
    if language_slug:
        lang = Language.query.filter_by(slug=language_slug).first()
        if lang:
            q = q.filter(Problem.language_id == lang.id)
        else:
            return jsonify({"problems": []})

    if sort_by == "newest":
        q = q.order_by(Problem.created_at.desc(), Problem.id.desc())
    elif sort_by == "xp_desc":
        q = q.order_by(Problem.xp_reward.desc(), Problem.id.asc())
    else:
        q = q.order_by(Problem.id.asc())

    problems = q.all()
    if search:
        problems = [
            p
            for p in problems
            if search in p.title.lower()
            or search in (p.category.name.lower() if p.category else "")
            or any(search in t.name.lower() for t in p.tags)
        ]

    solved_ids = get_solved_problem_ids(user.id)
    attempted_ids = get_attempted_problem_ids(user.id)

    # Acceptance stats per problem
    total_sub_rows = (
        db.session.query(Submission.problem_id, func.count(Submission.id))
        .group_by(Submission.problem_id)
        .all()
    )
    acc_sub_rows = (
        db.session.query(Submission.problem_id, func.count(Submission.id))
        .filter(Submission.status == "accepted")
        .group_by(Submission.problem_id)
        .all()
    )
    total_map = {pid: int(cnt) for pid, cnt in total_sub_rows}
    acc_map = {pid: int(cnt) for pid, cnt in acc_sub_rows}

    diff_rank = {"easy": 1, "medium": 2, "hard": 3}
    if sort_by == "difficulty_asc":
        problems.sort(key=lambda p: (diff_rank.get(p.difficulty, 2), p.id))
    elif sort_by == "difficulty_desc":
        problems.sort(key=lambda p: (-diff_rank.get(p.difficulty, 2), p.id))

    result = []
    for p in problems:
        is_solved = p.id in solved_ids
        if status_filter == "solved" and not is_solved:
            continue
        if status_filter == "unsolved" and is_solved:
            continue
        item = p.to_student_dict(include_details=False)
        item["solve_status"] = "solved" if is_solved else ("attempted" if p.id in attempted_ids else "unsolved")
        tot = total_map.get(p.id, 0)
        acc = acc_map.get(p.id, 0)
        item["acceptance_rate"] = round((acc / tot) * 100) if tot > 0 else None
        item["submission_count"] = tot
        result.append(item)

    return jsonify({"problems": result})


@problems_api.get("/problems/<slug>")
@login_required()
def get_problem_detail(slug: str):
    user = g.current_user
    problem = Problem.query.filter_by(slug=slug).first()
    if not problem or (problem.status != "published" and not user.is_admin_or_host):
        return jsonify({"error": "Problem not found."}), 404

    solved_ids = get_solved_problem_ids(user.id)
    subs = (
        Submission.query.filter_by(user_id=user.id, problem_id=problem.id)
        .order_by(Submission.created_at.desc())
        .limit(20)
        .all()
    )
    payload = problem.to_student_dict(include_details=True)
    payload["is_solved"] = problem.id in solved_ids
    payload["submissions"] = [s.to_dict(include_code=True) for s in subs]
    return jsonify({"problem": payload})


@problems_api.post("/problems/<slug>/run")
@login_required()
@limiter.limit("30 per minute")
def run_problem_code(slug: str):
    user = g.current_user
    problem = Problem.query.filter_by(slug=slug).first()
    if not problem or (problem.status != "published" and not user.is_admin_or_host):
        return jsonify({"error": "Problem not found."}), 404

    data = request.get_json(silent=True) or {}
    code = data.get("code") or ""
    if not code.strip():
        return jsonify({"error": "Please write some code before running."}), 400
    if len(code) > 65536:
        return jsonify({"error": "Code exceeds maximum size limit (64KB)."}), 400

    lang_slug = (data.get("language") or (problem.language.slug if problem.language else "python")).strip().lower()
    language = Language.query.filter_by(slug=lang_slug, is_enabled=True).first()
    if not language:
        return jsonify({"error": "Unsupported programming language."}), 400

    use_custom = bool(data.get("use_custom_input", False))
    if use_custom:
        custom_stdin = data.get("custom_input") or ""
        res = run_code(
            language=language,
            code=code,
            stdin=custom_stdin,
            time_limit=problem.time_limit,
            memory_limit_kb=problem.memory_limit_kb,
        )
        return jsonify(
            {
                "mode": "custom",
                "status": res.status,
                "stdout": res.stdout,
                "stderr": res.stderr,
                "compile_output": res.compile_output,
                "time_ms": res.time_ms,
                "memory_kb": res.memory_kb,
                "error_detail": res.error_detail,
                "execution_engine": res.engine,
            }
        )

    # Run against public test cases only (NEVER hidden test cases on Run!)
    eval_res = evaluate_submission(
        language=language,
        code=code,
        public_cases=problem.public_test_cases,
        hidden_cases=[],
        default_time_limit=problem.time_limit,
        default_memory_kb=problem.memory_limit_kb,
    )
    eval_res["mode"] = "sample"
    return jsonify(eval_res)


@problems_api.post("/problems/<slug>/submit")
@login_required()
@limiter.limit("30 per minute")
def submit_problem_code(slug: str):
    user = g.current_user
    problem = Problem.query.filter_by(slug=slug).first()
    if not problem or problem.status != "published":
        return jsonify({"error": "Problem not found or not accepting submissions."}), 404

    data = request.get_json(silent=True) or {}
    code = data.get("code") or ""
    if not code.strip():
        return jsonify({"error": "Cannot submit empty code."}), 400
    if len(code) > 65536:
        return jsonify({"error": "Code exceeds maximum size limit (64KB)."}), 400

    lang_slug = (data.get("language") or (problem.language.slug if problem.language else "python")).strip().lower()
    language = Language.query.filter_by(slug=lang_slug, is_enabled=True).first()
    if not language:
        return jsonify({"error": "Unsupported programming language."}), 400

    eval_res = evaluate_submission(
        language=language,
        code=code,
        public_cases=problem.public_test_cases,
        hidden_cases=problem.hidden_test_cases,
        default_time_limit=problem.time_limit,
        default_memory_kb=problem.memory_limit_kb,
    )

    submission = Submission(
        user_id=user.id,
        problem_id=problem.id,
        language_id=language.id,
        code=code,
        status=eval_res["status"],
        passed_test_cases=eval_res["passed_test_cases"],
        total_test_cases=eval_res["total_test_cases"],
        execution_time_ms=eval_res["execution_time_ms"],
        memory_kb=eval_res["memory_kb"],
        error_message=eval_res["error_message"],
        test_results_json=eval_res["test_results"],
        execution_engine=eval_res["execution_engine"],
    )
    db.session.add(submission)
    db.session.flush()

    xp_awarded = 0
    daily_bonus = 0
    is_first_accept = False
    newly_unlocked = []

    if eval_res["status"] == "accepted":
        was_awarded, _ = award_xp(
            user=user,
            amount=problem.xp_reward,
            source_type="problem_solve",
            source_id=problem.id,
            description=f"Solved {problem.title} ({problem.difficulty.title()})",
        )
        if was_awarded:
            xp_awarded = problem.xp_reward
            is_first_accept = True
            submission.xp_awarded = xp_awarded
            submission.is_first_accept = True

        daily_awarded, daily_amt = check_and_award_daily_bonus(user, problem.id)
        if daily_awarded:
            daily_bonus = daily_amt
            submission.xp_awarded += daily_amt

        update_user_streak(user)
        db.session.commit()

        if is_first_accept or daily_awarded:
            record_activity(
                user_id=user.id,
                activity_type="problem_solved",
                title=f"{user.full_name} solved {problem.title}",
                description=f"{problem.difficulty.title()} • +{xp_awarded + daily_bonus} XP",
                link=f"/problems/{problem.slug}",
                metadata={"problem_slug": problem.slug, "difficulty": problem.difficulty},
            )
        newly_unlocked = evaluate_and_unlock_achievements(user)
    else:
        db.session.commit()

    return jsonify(
        {
            "submission": submission.to_dict(include_code=False),
            "xp_awarded": xp_awarded,
            "daily_bonus_awarded": daily_bonus,
            "is_first_accept": is_first_accept,
            "newly_unlocked_achievements": newly_unlocked,
            "total_xp": user.total_xp,
            "current_streak": user.current_streak,
        }
    )


@problems_api.get("/problems/<slug>/submissions")
@login_required()
def problem_submissions(slug: str):
    problem = Problem.query.filter_by(slug=slug).first()
    if not problem:
        return jsonify({"error": "Problem not found."}), 404
    subs = (
        Submission.query.filter_by(user_id=g.current_user.id, problem_id=problem.id)
        .order_by(Submission.created_at.desc())
        .limit(30)
        .all()
    )
    return jsonify({"submissions": [s.to_dict(include_code=True) for s in subs]})


@problems_api.get("/submissions/<int:sub_id>")
@login_required()
def get_submission(sub_id: int):
    sub = db.session.get(Submission, sub_id)
    if not sub:
        return jsonify({"error": "Submission not found."}), 404
    if sub.user_id != g.current_user.id and not g.current_user.is_admin_or_host:
        return jsonify({"error": "Forbidden."}), 403
    return jsonify({"submission": sub.to_dict(include_code=True)})
