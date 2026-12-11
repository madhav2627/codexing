from app.extensions import db
from app.models.community import ActivityFeed, Notification
from app.models.user import User


def create_notification(user_id: int, notif_type: str, title: str, message: str = "", link: str = "") -> Notification | None:
    user = db.session.get(User, user_id)
    if not user or user.status == "suspended":
        return None

    prefs = user.notification_preferences or {}
    pref_map = {
        "daily_challenge": "daily_challenge",
        "contest_announced": "contests",
        "contest_starting": "contests",
        "achievement_unlocked": "achievements",
        "friend_activity": "friend_activity",
        "admin_announcement": "announcements",
    }
    pref_key = pref_map.get(notif_type)
    if pref_key and prefs.get(pref_key) is False:
        return None

    notif = Notification(
        user_id=user_id,
        type=notif_type,
        title=title[:160],
        message=message,
        link=link[:255],
    )
    db.session.add(notif)
    db.session.commit()
    return notif


def broadcast_notification(notif_type: str, title: str, message: str = "", link: str = "") -> int:
    active_users = User.query.filter_by(status="active").all()
    count = 0
    for u in active_users:
        prefs = u.notification_preferences or {}
        if notif_type == "admin_announcement" and prefs.get("announcements") is False:
            continue
        if notif_type in ("contest_announced", "contest_starting") and prefs.get("contests") is False:
            continue
        db.session.add(
            Notification(
                user_id=u.id,
                type=notif_type,
                title=title[:160],
                message=message,
                link=link[:255],
            )
        )
        count += 1
    db.session.commit()
    return count


def record_activity(user_id: int, activity_type: str, title: str, description: str = "", link: str = "", metadata: dict | None = None):
    item = ActivityFeed(
        user_id=user_id,
        activity_type=activity_type,
        title=title[:180],
        description=description[:255],
        link=link[:255],
        metadata_json=metadata or {},
    )
    db.session.add(item)
    db.session.commit()
    return item
