from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models.submission import Submission, XPTransaction
from app.models.user import User, utcnow


def recompute_user_xp(user: User) -> int:
    total = (
        db.session.query(func.coalesce(func.sum(XPTransaction.amount), 0))
        .filter(XPTransaction.user_id == user.id)
        .scalar()
    )
    user.total_xp = int(total or 0)
    db.session.commit()
    return user.total_xp


def award_xp(user: User, amount: int, source_type: str, source_id: int, description: str) -> tuple[bool, int]:
    """
    Idempotently awards XP for a given (user, source_type, source_id).
    Returns (was_awarded, new_total_xp).
    """
    if amount <= 0:
        return False, user.total_xp

    existing = XPTransaction.query.filter_by(
        user_id=user.id,
        source_type=source_type,
        source_id=source_id,
    ).first()
    if existing:
        return False, user.total_xp

    tx = XPTransaction(
        user_id=user.id,
        amount=int(amount),
        source_type=source_type,
        source_id=int(source_id),
        description=description[:255],
    )
    db.session.add(tx)
    try:
        db.session.flush()
    except IntegrityError:
        db.session.rollback()
        return False, user.total_xp

    total = recompute_user_xp(user)
    return True, total


def update_user_streak(user: User, solve_date: date | None = None) -> int:
    today = solve_date or datetime.now(timezone.utc).date()
    last = user.last_solved_date

    if last == today:
        return user.current_streak
    elif last == today - timedelta(days=1):
        user.current_streak = (user.current_streak or 0) + 1
    else:
        user.current_streak = 1

    user.last_solved_date = today
    if user.current_streak > (user.best_streak or 0):
        user.best_streak = user.current_streak
    db.session.commit()
    return user.current_streak


def get_solved_problem_ids(user_id: int) -> set[int]:
    rows = (
        db.session.query(Submission.problem_id)
        .filter(Submission.user_id == user_id, Submission.status == "accepted")
        .distinct()
        .all()
    )
    return {r[0] for r in rows}


def get_attempted_problem_ids(user_id: int) -> set[int]:
    rows = (
        db.session.query(Submission.problem_id)
        .filter(Submission.user_id == user_id)
        .distinct()
        .all()
    )
    return {r[0] for r in rows}


def _period_cutoff(period: str) -> datetime | None:
    now = utcnow()
    if period == "daily":
        return now.replace(hour=0, minute=0, second=0, microsecond=0)
    if period == "weekly":
        return now - timedelta(days=7)
    if period == "monthly":
        return now - timedelta(days=30)
    return None


def get_leaderboard_rows(period: str = "all", limit: int = 100) -> list[dict]:
    cutoff = _period_cutoff(period)

    # Solved counts per user (respecting period if filtered)
    solved_q = db.session.query(
        Submission.user_id,
        func.count(func.distinct(Submission.problem_id)).label("solved_count"),
    ).filter(Submission.status == "accepted")
    if cutoff:
        solved_q = solved_q.filter(Submission.created_at >= cutoff)
    solved_map = {r.user_id: int(r.solved_count) for r in solved_q.group_by(Submission.user_id).all()}

    users = User.query.filter(User.status == "active").all()

    if cutoff:
        xp_rows = (
            db.session.query(
                XPTransaction.user_id,
                func.coalesce(func.sum(XPTransaction.amount), 0).label("period_xp"),
            )
            .filter(XPTransaction.created_at >= cutoff)
            .group_by(XPTransaction.user_id)
            .all()
        )
        xp_map = {r.user_id: int(r.period_xp) for r in xp_rows}
    else:
        xp_map = {u.id: int(u.total_xp or 0) for u in users}

    rows = []
    for u in users:
        xp_val = xp_map.get(u.id, 0)
        solved_val = solved_map.get(u.id, 0)
        rows.append(
            {
                "user_id": u.id,
                "full_name": u.full_name,
                "initials": u.initials,
                "avatar_color": u.avatar_color,
                "role": u.role_name,
                "is_demo": u.is_demo,
                "preferred_language": u.preferred_language.display_name if u.preferred_language else "Python",
                "problems_solved": solved_val,
                "xp": xp_val,
                "total_xp": u.total_xp,
                "current_streak": u.current_streak,
                "created_at": u.created_at,
            }
        )

    rows.sort(key=lambda r: (-r["xp"], -r["problems_solved"], -r["current_streak"], r["user_id"]))
    for idx, item in enumerate(rows, start=1):
        item["rank"] = idx
        item.pop("created_at", None)
    return rows[:limit]


def get_user_rank(user_id: int, period: str = "all") -> dict | None:
    all_rows = get_leaderboard_rows(period=period, limit=10000)
    for row in all_rows:
        if row["user_id"] == user_id:
            return row
    return None
