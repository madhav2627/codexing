from flask import Blueprint, g, jsonify, request
from sqlalchemy import func

from app.auth.security import login_required
from app.compiler.service import evaluate_submission
from app.extensions import db, limiter
from app.models.contest import Contest, ContestParticipant, ContestSubmission
from app.models.language import Language
from app.models.problem import Problem
from app.models.submission import Submission
from app.models.user import utcnow
from app.services.achievement_service import evaluate_and_unlock_achievements
from app.services.notification_service import record_activity

contests_api = Blueprint("contests_api", __name__, url_prefix="/api/contests")


def _build_contest_leaderboard(contest: Contest) -> list[dict]:
    participants = ContestParticipant.query.filter_by(contest_id=contest.id).all()
    subs = (
        ContestSubmission.query.filter_by(contest_id=contest.id)
        .order_by(ContestSubmission.submitted_at.asc())
        .all()
    )

    user_stats = {}
    for p in participants:
        if not p.user:
            continue
        user_stats[p.user_id] = {
            "user_id": p.user_id,
            "full_name": p.user.full_name,
            "initials": p.user.initials,
            "avatar_color": p.user.avatar_color,
            "score": 0,
            "solved_problems": set(),
            "last_accept_time": None,
            "penalty_minutes": 0,
        }

    for s in subs:
        if s.user_id not in user_stats and s.user:
            user_stats[s.user_id] = {
                "user_id": s.user_id,
                "full_name": s.user.full_name,
                "initials": s.user.initials,
                "avatar_color": s.user.avatar_color,
                "score": 0,
                "solved_problems": set(),
                "last_accept_time": None,
                "penalty_minutes": 0,
            }
        st = user_stats.get(s.user_id)
        if not st:
            continue
        if s.status == "accepted" and s.problem_id not in st["solved_problems"]:
            st["solved_problems"].add(s.problem_id)
            st["score"] += int(s.score_awarded or 0)
            elapsed_min = max(0, int((s.submitted_at - contest.start_time).total_seconds() // 60))
            st["penalty_minutes"] += elapsed_min
            st["last_accept_time"] = s.submitted_at.isoformat()

    rows = []
    for st in user_stats.values():
        rows.append(
            {
                "user_id": st["user_id"],
                "full_name": st["full_name"],
                "initials": st["initials"],
                "avatar_color": st["avatar_color"],
                "score": st["score"],
                "problems_solved": len(st["solved_problems"]),
                "penalty_minutes": st["penalty_minutes"],
                "last_accept_time": st["last_accept_time"],
            }
        )

    rows.sort(key=lambda r: (-r["score"], -r["problems_solved"], r["penalty_minutes"], r["user_id"]))
    for idx, r in enumerate(rows, start=1):
        r["rank"] = idx
    return rows


@contests_api.get("")
@login_required()
def list_contests():
    user = g.current_user
    contests = Contest.query.order_by(Contest.start_time.desc()).all()
    reg_ids = {
        cp.contest_id
        for cp in ContestParticipant.query.filter_by(user_id=user.id).all()
    }

    items = []
    for c in contests:
        d = c.to_dict(include_problems=False)
        d["is_registered"] = c.id in reg_ids
        items.append(d)

    return jsonify({"contests": items, "server_time": utcnow().isoformat() + "Z"})


@contests_api.get("/<slug>")
@login_required()
def get_contest_detail(slug: str):
    user = g.current_user
    contest = Contest.query.filter_by(slug=slug).first()
    if not contest:
        return jsonify({"error": "Contest not found."}), 404

    status = contest.computed_status
    # Only expose contest problems once contest is active or ended (or to admins)
    can_view_problems = status in ("active", "ended") or user.is_admin_or_host
    data = contest.to_dict(include_problems=can_view_problems)

    is_registered = (
        ContestParticipant.query.filter_by(contest_id=contest.id, user_id=user.id).first()
        is not None
    )
    data["is_registered"] = is_registered
    data["server_time"] = utcnow().isoformat() + "Z"

    # Annotate user's solve status for each contest problem
    my_subs = (
        ContestSubmission.query.filter_by(contest_id=contest.id, user_id=user.id)
        .order_by(ContestSubmission.submitted_at.desc())
        .all()
    )
    accepted_pids = {s.problem_id for s in my_subs if s.status == "accepted"}
    if "problems" in data:
        for p in data["problems"]:
            p["solved_in_contest"] = p["id"] in accepted_pids

    data["my_submissions"] = [
        {
            "id": s.id,
            "problem_id": s.problem_id,
            "problem_title": s.problem.title if s.problem else "",
            "status": s.status,
            "score_awarded": s.score_awarded,
            "submitted_at": s.submitted_at.isoformat() + "Z",
        }
        for s in my_subs
    ]
    data["leaderboard"] = _build_contest_leaderboard(contest)
    return jsonify({"contest": data})


@contests_api.post("/<slug>/register")
@login_required()
def register_for_contest(slug: str):
    user = g.current_user
    contest = Contest.query.filter_by(slug=slug).first()
    if not contest:
        return jsonify({"error": "Contest not found."}), 404

    if contest.computed_status == "ended":
        return jsonify({"error": "This contest has already ended."}), 400

    existing = ContestParticipant.query.filter_by(contest_id=contest.id, user_id=user.id).first()
    if existing:
        return jsonify({"message": "Already registered for this contest.", "is_registered": True})

    db.session.add(ContestParticipant(contest_id=contest.id, user_id=user.id))
    db.session.commit()
    record_activity(
        user_id=user.id,
        activity_type="contest_joined",
        title=f"{user.full_name} registered for {contest.title}",
        description="Upcoming coding contest",
        link=f"/contests/{contest.slug}",
    )
    return jsonify({"message": "Successfully registered for contest.", "is_registered": True}), 201


@contests_api.post("/<slug>/submit")
@login_required()
@limiter.limit("30 per minute")
def submit_contest_solution(slug: str):
    user = g.current_user
    contest = Contest.query.filter_by(slug=slug).first()
    if not contest:
        return jsonify({"error": "Contest not found."}), 404

    # Server-side time validation
    now = utcnow()
    if contest.manual_status == "ended" or now > contest.end_time:
        return jsonify({"error": "Contest deadline has passed. Submissions are closed."}), 403
    if contest.computed_status == "upcoming" or now < contest.start_time:
        return jsonify({"error": "Contest has not started yet."}), 403

    participant = ContestParticipant.query.filter_by(contest_id=contest.id, user_id=user.id).first()
    if not participant:
        return jsonify({"error": "Please register for this contest before submitting solutions."}), 403

    data = request.get_json(silent=True) or {}
    problem_slug = (data.get("problem_slug") or "").strip()
    code = data.get("code") or ""
    if not code.strip():
        return jsonify({"error": "Cannot submit empty code."}), 400

    problem = Problem.query.filter_by(slug=problem_slug).first()
    if not problem:
        return jsonify({"error": "Problem not found."}), 404

    cp = next((item for item in contest.contest_problems if item.problem_id == problem.id), None)
    if not cp:
        return jsonify({"error": "This problem is not part of the contest."}), 400

    lang_slug = (data.get("language") or (problem.language.slug if problem.language else "python")).strip().lower()
    language = Language.query.filter_by(slug=lang_slug, is_enabled=True).first()
    if not language:
        return jsonify({"error": "Unsupported language."}), 400

    eval_res = evaluate_submission(
        language=language,
        code=code,
        public_cases=problem.public_test_cases,
        hidden_cases=problem.hidden_test_cases,
        default_time_limit=problem.time_limit,
        default_memory_kb=problem.memory_limit_kb,
    )

    sub = Submission(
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
    db.session.add(sub)
    db.session.flush()

    score_awarded = 0
    if eval_res["status"] == "accepted":
        already_accepted = ContestSubmission.query.filter_by(
            contest_id=contest.id,
            user_id=user.id,
            problem_id=problem.id,
            status="accepted",
        ).first()
        if not already_accepted:
            score_awarded = cp.points

    c_sub = ContestSubmission(
        contest_id=contest.id,
        user_id=user.id,
        problem_id=problem.id,
        submission_id=sub.id,
        status=eval_res["status"],
        score_awarded=score_awarded,
        submitted_at=now,
    )
    db.session.add(c_sub)
    db.session.commit()

    newly_unlocked = []
    if eval_res["status"] == "accepted":
        if score_awarded > 0:
            record_activity(
                user_id=user.id,
                activity_type="contest_completed",
                title=f"{user.full_name} solved {problem.title} in {contest.title}",
                description=f"+{score_awarded} contest points",
                link=f"/contests/{contest.slug}",
            )
        newly_unlocked = evaluate_and_unlock_achievements(user)

    return jsonify(
        {
            "submission": sub.to_dict(include_code=False),
            "contest_score_awarded": score_awarded,
            "newly_unlocked_achievements": newly_unlocked,
            "leaderboard": _build_contest_leaderboard(contest),
        }
    )
