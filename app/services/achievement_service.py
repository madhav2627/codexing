from sqlalchemy import func

from app.extensions import db
from app.models.contest import ContestSubmission
from app.models.problem import Problem
from app.models.submission import Achievement, Submission, UserAchievement
from app.models.user import User
from app.services.notification_service import create_notification, record_activity


def evaluate_and_unlock_achievements(user: User) -> list[dict]:
    """
    Evaluates all achievement criteria for the user and awards newly unlocked badges.
    Returns list of newly unlocked achievement dicts.
    """
    existing_ids = {
        ua.achievement_id
        for ua in UserAchievement.query.filter_by(user_id=user.id).all()
    }
    achievements = Achievement.query.order_by(Achievement.sort_order).all()

    solved_problem_ids = [
        r[0]
        for r in db.session.query(func.distinct(Submission.problem_id))
        .filter(Submission.user_id == user.id, Submission.status == "accepted")
        .all()
    ]
    solved_count = len(solved_problem_ids)

    hard_solved = 0
    if solved_problem_ids:
        hard_solved = Problem.query.filter(
            Problem.id.in_(solved_problem_ids),
            Problem.difficulty == "hard",
        ).count()

    contest_completed = ContestSubmission.query.filter_by(
        user_id=user.id,
        status="accepted",
    ).count()

    newly_unlocked = []
    for ach in achievements:
        if ach.id in existing_ids:
            continue

        met = False
        ctype = ach.criteria_type
        cval = ach.criteria_value

        if ctype == "problems_solved":
            met = solved_count >= cval
        elif ctype == "streak_days":
            met = (user.current_streak or 0) >= cval or (user.best_streak or 0) >= cval
        elif ctype == "contests_completed":
            met = contest_completed >= cval
        elif ctype == "problem_master":
            met = solved_count >= cval and hard_solved >= 3

        if met:
            db.session.add(UserAchievement(user_id=user.id, achievement_id=ach.id))
            db.session.commit()
            newly_unlocked.append(ach.to_dict())

            create_notification(
                user_id=user.id,
                notif_type="achievement_unlocked",
                title=f"Achievement Unlocked: {ach.title}",
                message=ach.description,
                link="/profile",
            )
            record_activity(
                user_id=user.id,
                activity_type="achievement_unlocked",
                title=f"{user.full_name} unlocked {ach.title}",
                description=ach.description,
                link="/profile",
                metadata={"achievement_slug": ach.slug},
            )

    return newly_unlocked
