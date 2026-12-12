from flask import Blueprint, current_app, g, redirect, render_template, request, url_for

from app.auth.security import consume_auth_token, login_required, require_roles
from app.extensions import db
from app.models.user import PlatformSetting, utcnow

pages = Blueprint("pages", __name__)


def _redirect_if_authenticated():
    user = getattr(g, "current_user", None)
    if not user:
        return None
    req_verify = bool(current_app.config.get("REQUIRE_EMAIL_VERIFICATION", True))
    if req_verify and not user.email_verified:
        return redirect(url_for("pages.verify_email_pending_page"))
    if user.status == "pending_approval":
        return redirect(url_for("pages.pending_approval_page"))
    if not user.onboarding_completed:
        return redirect(url_for("pages.onboarding_page"))
    return redirect(url_for("pages.dashboard_page"))


@pages.get("/")
def index():
    if getattr(g, "current_user", None):
        return _redirect_if_authenticated()
    return redirect(url_for("pages.login_page"))


@pages.get("/login")
def login_page():
    redir = _redirect_if_authenticated()
    if redir:
        return redir
    return render_template("auth/login.html")


@pages.get("/register")
def register_page():
    redir = _redirect_if_authenticated()
    if redir:
        return redir
    reg_mode_row = db.session.get(PlatformSetting, "registration_mode")
    reg_mode = reg_mode_row.value if reg_mode_row else "invite_or_approval"
    return render_template("auth/register.html", registration_mode=reg_mode)


@pages.get("/verify-email")
def verify_email_page():
    token = (request.args.get("token") or "").strip()
    verified = False
    error = ""
    if token:
        user = consume_auth_token(token, "email_verify")
        if user:
            reg_mode_row = db.session.get(PlatformSetting, "registration_mode")
            reg_mode = reg_mode_row.value if reg_mode_row else "invite_or_approval"
            user.email_verified = True
            user.email_verified_at = utcnow()
            if user.status == "pending_verification":
                user.status = "active" if (user.invited_by_code or reg_mode == "open") else "pending_approval"
            db.session.commit()
            verified = True
        else:
            error = "Verification link is invalid or has expired."
    return render_template("auth/verify_email.html", verified=verified, error=error, token=token)


@pages.get("/verify-email-pending")
@login_required(allow_unverified=True, allow_unonboarded=True)
def verify_email_pending_page():
    if g.current_user.email_verified:
        return _redirect_if_authenticated()
    return render_template("auth/verify_email_pending.html")


@pages.get("/pending-approval")
@login_required(allow_unverified=True, allow_unonboarded=True)
def pending_approval_page():
    if g.current_user.status == "active":
        return _redirect_if_authenticated()
    return render_template("auth/pending_approval.html")


@pages.get("/forgot-password")
def forgot_password_page():
    return render_template("auth/forgot_password.html")


@pages.get("/reset-password")
def reset_password_page():
    token = (request.args.get("token") or "").strip()
    return render_template("auth/reset_password.html", token=token)


@pages.get("/onboarding")
@login_required(allow_unonboarded=True)
def onboarding_page():
    if g.current_user.onboarding_completed:
        return redirect(url_for("pages.dashboard_page"))
    return render_template("auth/onboarding.html")


# ---------------------------------------------------------------------------
# Student Dedicated Pages
# ---------------------------------------------------------------------------
@pages.get("/dashboard")
@login_required()
def dashboard_page():
    return render_template("student/dashboard.html", active_nav="dashboard")


@pages.get("/learn")
@login_required()
def learn_page():
    return render_template("student/learn.html", active_nav="learn")


@pages.get("/learn/<slug>")
@login_required()
def lesson_detail_page(slug: str):
    return render_template("student/lesson_detail.html", active_nav="learn", lesson_slug=slug)


@pages.get("/problems")
@login_required()
def problems_page():
    return render_template("student/problems.html", active_nav="problems")


@pages.get("/problems/<slug>")
@login_required()
def problem_detail_page(slug: str):
    return render_template("student/problem_detail.html", active_nav="problems", problem_slug=slug)


@pages.get("/aptitude")
@login_required()
def aptitude_page():
    return render_template("student/aptitude.html", active_nav="aptitude")


@pages.get("/aptitude/category/<slug>")
@login_required()
def aptitude_category_page(slug: str):
    return render_template("student/aptitude_category.html", active_nav="aptitude", category_slug=slug)


@pages.get("/aptitude/topic/<slug>")
@login_required()
def aptitude_topic_page(slug: str):
    return render_template("student/aptitude_topic.html", active_nav="aptitude", topic_slug=slug)


@pages.get("/aptitude/test/<int:session_id>")
@login_required()
def aptitude_session_page(session_id: int):
    return render_template("student/aptitude_session.html", active_nav="aptitude", session_id=session_id)


@pages.get("/ide")
@login_required()
def ide_page():
    return render_template("student/ide.html", active_nav="ide")


@pages.get("/contests")
@login_required()
def contests_page():
    return render_template("student/contests.html", active_nav="contests")


@pages.get("/contests/<slug>")
@login_required()
def contest_detail_page(slug: str):
    return render_template("student/contest_detail.html", active_nav="contests", contest_slug=slug)


@pages.get("/daily-challenge")
@login_required()
def daily_challenge_page():
    return render_template("student/daily_challenge.html", active_nav="problems")


@pages.get("/leaderboard")
@login_required()
def leaderboard_page():
    return render_template("student/leaderboard.html", active_nav="leaderboard")


@pages.get("/community")
@login_required()
def community_page():
    return render_template("student/community.html", active_nav="community")


@pages.get("/notifications")
@login_required()
def notifications_page():
    return render_template("student/notifications.html", active_nav="")


@pages.get("/profile")
@login_required()
def my_profile_page():
    return render_template("student/profile.html", active_nav="profile", target_user_id=g.current_user.id)


@pages.get("/users/<int:user_id>")
@login_required()
def user_profile_page(user_id: int):
    return render_template("student/profile.html", active_nav="leaderboard", target_user_id=user_id)


@pages.get("/settings")
@login_required()
def settings_page():
    return render_template("student/settings.html", active_nav="settings")


# ---------------------------------------------------------------------------
# Admin Dedicated Pages (Hidden & Blocked for Normal Students)
# ---------------------------------------------------------------------------
@pages.get("/admin")
@require_roles("HOST", "ADMIN")
def admin_dashboard_page():
    return render_template("admin/dashboard.html", active_nav="admin_dashboard")


@pages.get("/admin/problems")
@require_roles("HOST", "ADMIN")
def admin_problems_page():
    return render_template("admin/problems.html", active_nav="admin_problems")


@pages.get("/admin/problems/new")
@require_roles("HOST", "ADMIN")
def admin_problem_new_page():
    return render_template("admin/problem_editor.html", active_nav="admin_problems", problem_id=None)


@pages.get("/admin/problems/<int:problem_id>/edit")
@require_roles("HOST", "ADMIN")
def admin_problem_edit_page(problem_id: int):
    return render_template("admin/problem_editor.html", active_nav="admin_problems", problem_id=problem_id)


@pages.get("/admin/problems/import")
@require_roles("HOST", "ADMIN")
def admin_problem_import_page():
    return render_template("admin/problem_import.html", active_nav="admin_problems")


@pages.get("/admin/learn")
@require_roles("HOST", "ADMIN")
def admin_learn_page():
    return render_template("admin/learn.html", active_nav="admin_learn")


@pages.get("/admin/test-cases")
@require_roles("HOST", "ADMIN")
def admin_test_cases_page():
    return render_template("admin/test_cases.html", active_nav="admin_test_cases")


@pages.get("/admin/students")
@require_roles("HOST", "ADMIN")
def admin_students_page():
    return render_template("admin/students.html", active_nav="admin_students")


@pages.get("/admin/contests")
@require_roles("HOST", "ADMIN")
def admin_contests_page():
    return render_template("admin/contests.html", active_nav="admin_contests")


@pages.get("/admin/analytics")
@require_roles("HOST", "ADMIN")
def admin_analytics_page():
    return render_template("admin/analytics.html", active_nav="admin_analytics")


@pages.get("/admin/settings")
@require_roles("HOST", "ADMIN")
def admin_settings_page():
    return render_template("admin/settings.html", active_nav="admin_settings")


# ---------------------------------------------------------------------------
# Admin Aptitude Management Subsections
# ---------------------------------------------------------------------------
@pages.get("/admin/aptitude")
@require_roles("HOST", "ADMIN")
def admin_aptitude_overview_page():
    return render_template("admin/aptitude_overview.html", active_nav="admin_aptitude_overview")


@pages.get("/admin/aptitude/syllabus")
@require_roles("HOST", "ADMIN")
def admin_aptitude_syllabus_page():
    return render_template("admin/aptitude_syllabus.html", active_nav="admin_aptitude_syllabus")


@pages.get("/admin/aptitude/questions")
@require_roles("HOST", "ADMIN")
def admin_aptitude_questions_page():
    return render_template("admin/aptitude_questions.html", active_nav="admin_aptitude_questions")


@pages.get("/admin/aptitude/import")
@require_roles("HOST", "ADMIN")
def admin_aptitude_import_page():
    return render_template("admin/aptitude_import.html", active_nav="admin_aptitude_import")


@pages.get("/admin/aptitude/mocks")
@require_roles("HOST", "ADMIN")
def admin_aptitude_mocks_page():
    return render_template("admin/aptitude_mocks.html", active_nav="admin_aptitude_mocks")


@pages.get("/admin/aptitude/daily")
@require_roles("HOST", "ADMIN")
def admin_aptitude_daily_page():
    return render_template("admin/aptitude_daily.html", active_nav="admin_aptitude_daily")


@pages.get("/admin/aptitude/ai-settings")
@require_roles("HOST", "ADMIN")
def admin_aptitude_ai_page():
    return render_template("admin/aptitude_ai.html", active_nav="admin_aptitude_ai")


@pages.get("/admin/aptitude/analytics")
@require_roles("HOST", "ADMIN")
def admin_aptitude_analytics_page():
    return render_template("admin/aptitude_analytics.html", active_nav="admin_aptitude_analytics")
