from datetime import datetime, timedelta, timezone

from flask import Blueprint, g, jsonify, request

from app.auth.security import login_required, require_roles
from app.extensions import db
from app.models.community import ActivityFeed, Comment, Discussion, Notification
from app.models.problem import Problem
from app.models.submission import DailyChallenge
from app.services.daily_service import (
    get_or_create_todays_challenge,
    has_completed_daily,
    seconds_until_next_daily,
)
from app.services.xp_service import get_leaderboard_rows, get_user_rank

community_api = Blueprint("community_api", __name__, url_prefix="/api")


@community_api.get("/leaderboard")
@login_required()
def leaderboard():
    period = (request.args.get("period") or "all").strip().lower()
    if period not in ("daily", "weekly", "monthly", "all"):
        period = "all"
    search = (request.args.get("search") or "").strip().lower()

    rows = get_leaderboard_rows(period=period, limit=200)
    my_rank = next((r for r in rows if r["user_id"] == g.current_user.id), None)
    if not my_rank:
        my_rank = get_user_rank(g.current_user.id, period=period)

    if search:
        rows = [r for r in rows if search in r["full_name"].lower()]

    return jsonify({"period": period, "rows": rows, "my_rank": my_rank})


@community_api.get("/daily-challenge")
@login_required()
def daily_challenge():
    user = g.current_user
    today_dc = get_or_create_todays_challenge()

    today_payload = None
    if today_dc and today_dc.problem:
        today_payload = {
            "id": today_dc.id,
            "date": today_dc.challenge_date.isoformat(),
            "bonus_xp": today_dc.bonus_xp,
            "seconds_remaining": seconds_until_next_daily(),
            "completed": has_completed_daily(user.id, today_dc),
            "problem": today_dc.problem.to_student_dict(include_details=False),
        }

    cutoff = datetime.now(timezone.utc).date() - timedelta(days=30)
    history_rows = (
        DailyChallenge.query.filter(DailyChallenge.challenge_date >= cutoff)
        .order_by(DailyChallenge.challenge_date.desc())
        .all()
    )
    history = []
    for dc in history_rows:
        if not dc.problem:
            continue
        history.append(
            {
                "id": dc.id,
                "date": dc.challenge_date.isoformat(),
                "bonus_xp": dc.bonus_xp,
                "completed": has_completed_daily(user.id, dc),
                "problem": {
                    "title": dc.problem.title,
                    "slug": dc.problem.slug,
                    "difficulty": dc.problem.difficulty,
                    "xp_reward": dc.problem.xp_reward,
                },
            }
        )

    return jsonify({"today": today_payload, "history": history})


@community_api.get("/community/feed")
@login_required()
def activity_feed():
    activity_type = (request.args.get("type") or "").strip().lower()
    q = ActivityFeed.query
    if activity_type:
        q = q.filter_by(activity_type=activity_type)
    items = q.order_by(ActivityFeed.created_at.desc()).limit(40).all()
    return jsonify({"feed": [item.to_dict() for item in items]})


@community_api.get("/community/discussions")
@login_required()
def list_discussions():
    category = (request.args.get("category") or "").strip().lower()
    problem_slug = (request.args.get("problem_slug") or "").strip()
    search = (request.args.get("search") or "").strip().lower()

    q = Discussion.query.filter_by(is_deleted=False)
    if category:
        q = q.filter_by(category=category)
    if problem_slug:
        prob = Problem.query.filter_by(slug=problem_slug).first()
        if prob:
            q = q.filter_by(problem_id=prob.id)
        else:
            return jsonify({"discussions": []})

    rows = q.order_by(Discussion.is_pinned.desc(), Discussion.created_at.desc()).limit(100).all()
    if search:
        rows = [d for d in rows if search in d.title.lower() or search in d.body.lower()]
    return jsonify({"discussions": [d.to_dict(include_comments=False) for d in rows]})


@community_api.post("/community/discussions")
@login_required()
def create_discussion():
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    body = (data.get("body") or "").strip()
    category = (data.get("category") or "general").strip().lower()
    problem_slug = (data.get("problem_slug") or "").strip()

    if len(title) < 3 or len(title) > 180:
        return jsonify({"error": "Title must be between 3 and 180 characters."}), 400
    if len(body) < 5:
        return jsonify({"error": "Discussion content is too short."}), 400
    if category not in ("general", "problem_help", "approach", "hint"):
        category = "general"

    problem_id = None
    if problem_slug:
        prob = Problem.query.filter_by(slug=problem_slug, status="published").first()
        if prob:
            problem_id = prob.id

    disc = Discussion(
        author_id=g.current_user.id,
        problem_id=problem_id,
        category=category,
        title=title,
        body=body,
    )
    db.session.add(disc)
    db.session.commit()
    return jsonify({"message": "Discussion posted.", "discussion": disc.to_dict(include_comments=True)}), 201


@community_api.get("/community/discussions/<int:disc_id>")
@login_required()
def get_discussion(disc_id: int):
    disc = db.session.get(Discussion, disc_id)
    if not disc or disc.is_deleted:
        return jsonify({"error": "Discussion not found."}), 404
    return jsonify({"discussion": disc.to_dict(include_comments=True)})


@community_api.post("/community/discussions/<int:disc_id>/comments")
@login_required()
def post_comment(disc_id: int):
    disc = db.session.get(Discussion, disc_id)
    if not disc or disc.is_deleted:
        return jsonify({"error": "Discussion not found."}), 404
    if disc.is_locked and not g.current_user.is_admin_or_host:
        return jsonify({"error": "This discussion thread is locked."}), 403

    data = request.get_json(silent=True) or {}
    body = (data.get("body") or "").strip()
    if len(body) < 2:
        return jsonify({"error": "Comment cannot be empty."}), 400

    comment = Comment(discussion_id=disc.id, author_id=g.current_user.id, body=body)
    db.session.add(comment)
    db.session.commit()
    return jsonify({"message": "Comment added.", "comment": comment.to_dict()}), 201


@community_api.patch("/community/discussions/<int:disc_id>/moderate")
@require_roles("HOST", "ADMIN")
def moderate_discussion(disc_id: int):
    disc = db.session.get(Discussion, disc_id)
    if not disc:
        return jsonify({"error": "Discussion not found."}), 404
    data = request.get_json(silent=True) or {}
    if "is_pinned" in data:
        disc.is_pinned = bool(data["is_pinned"])
    if "is_locked" in data:
        disc.is_locked = bool(data["is_locked"])
    if "is_deleted" in data:
        disc.is_deleted = bool(data["is_deleted"])
    db.session.commit()
    return jsonify({"message": "Discussion updated.", "discussion": disc.to_dict(include_comments=False)})


@community_api.delete("/community/comments/<int:comment_id>")
@login_required()
def delete_comment(comment_id: int):
    comment = db.session.get(Comment, comment_id)
    if not comment or comment.is_deleted:
        return jsonify({"error": "Comment not found."}), 404
    if comment.author_id != g.current_user.id and not g.current_user.is_admin_or_host:
        return jsonify({"error": "Forbidden."}), 403
    comment.is_deleted = True
    db.session.commit()
    return jsonify({"message": "Comment deleted."})


@community_api.get("/notifications")
@login_required()
def list_notifications():
    notifs = (
        Notification.query.filter_by(user_id=g.current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(50)
        .all()
    )
    unread_count = Notification.query.filter_by(user_id=g.current_user.id, is_read=False).count()
    return jsonify(
        {
            "notifications": [n.to_dict() for n in notifs],
            "unread_count": unread_count,
        }
    )


@community_api.post("/notifications/<int:notif_id>/read")
@login_required()
def mark_notification_read(notif_id: int):
    notif = Notification.query.filter_by(id=notif_id, user_id=g.current_user.id).first()
    if not notif:
        return jsonify({"error": "Notification not found."}), 404
    notif.is_read = True
    db.session.commit()
    return jsonify({"message": "Marked as read."})


@community_api.post("/notifications/read-all")
@login_required()
def mark_all_notifications_read():
    Notification.query.filter_by(user_id=g.current_user.id, is_read=False).update({"is_read": True})
    db.session.commit()
    return jsonify({"message": "All notifications marked as read."})
