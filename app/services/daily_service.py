from datetime import datetime, timedelta, timezone

from app.extensions import db
from app.models.problem import Problem
from app.models.submission import DailyChallenge, Submission, XPTransaction
from app.services.xp_service import award_xp


def seconds_until_next_daily() -> int:
    now = datetime.now(timezone.utc)
    tomorrow = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return max(0, int((tomorrow - now).total_seconds()))


def get_or_create_todays_challenge() -> DailyChallenge | None:
    today = datetime.now(timezone.utc).date()
    existing = DailyChallenge.query.filter_by(challenge_date=today).first()
    if existing and existing.problem and existing.problem.status == "published":
        return existing

    # Avoid problems picked in the past 30 days
    recent_cutoff = today - timedelta(days=30)
    recent_ids = {
        dc.problem_id
        for dc in DailyChallenge.query.filter(DailyChallenge.challenge_date >= recent_cutoff).all()
    }

    candidates = Problem.query.filter_by(status="published").order_by(Problem.id).all()
    if not candidates:
        return None

    fresh = [p for p in candidates if p.id not in recent_ids]
    pool = fresh if fresh else candidates

    # Deterministic rotation based on date ordinal
    idx = today.toordinal() % len(pool)
    chosen = pool[idx]

    if existing:
        existing.problem_id = chosen.id
        db.session.commit()
        return existing

    dc = DailyChallenge(
        challenge_date=today,
        problem_id=chosen.id,
        bonus_xp=10,
    )
    db.session.add(dc)
    db.session.commit()
    return dc


def has_completed_daily(user_id: int, daily: DailyChallenge) -> bool:
    if not daily:
        return False
    tx = XPTransaction.query.filter_by(
        user_id=user_id,
        source_type="daily_challenge",
        source_id=daily.id,
    ).first()
    if tx:
        return True
    day_start = datetime.combine(daily.challenge_date, datetime.min.time())
    day_end = day_start + timedelta(days=1)
    accepted_today = Submission.query.filter(
        Submission.user_id == user_id,
        Submission.problem_id == daily.problem_id,
        Submission.status == "accepted",
        Submission.created_at >= day_start,
        Submission.created_at < day_end,
    ).first()
    return accepted_today is not None


def check_and_award_daily_bonus(user, problem_id: int) -> tuple[bool, int]:
    daily = get_or_create_todays_challenge()
    if not daily or daily.problem_id != problem_id:
        return False, 0
    awarded, _ = award_xp(
        user=user,
        amount=daily.bonus_xp,
        source_type="daily_challenge",
        source_id=daily.id,
        description=f"Daily Challenge Bonus ({daily.challenge_date.isoformat()}): {daily.problem.title}",
    )
    return awarded, daily.bonus_xp if awarded else 0
