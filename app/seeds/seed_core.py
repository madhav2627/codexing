from datetime import timedelta

from flask import current_app

from app.auth.security import hash_password, normalize_email
from app.extensions import db
from app.models.community import ActivityFeed, Discussion
from app.models.contest import Contest, ContestParticipant, ContestProblem
from app.models.language import Language, UserLanguage
from app.models.problem import Problem, ProblemCategory
from app.models.submission import Achievement, DailyChallenge
from app.models.user import Invitation, Permission, PlatformSetting, Role, User, utcnow
from app.seeds.seed_lessons import seed_lessons
from app.seeds.seed_problems import seed_problems


def seed_roles_and_permissions():
    perms_data = [
        ("manage_admins", "Create and remove administrators"),
        ("manage_settings", "Manage platform configuration and defaults"),
        ("manage_problems", "Create, edit, publish, and import problems"),
        ("manage_test_cases", "Manage public and hidden test cases"),
        ("manage_lessons", "Create and edit learning modules"),
        ("manage_students", "View, approve, suspend, and invite students"),
        ("manage_contests", "Create, schedule, and manage contests"),
        ("view_analytics", "View platform analytics"),
        ("moderate_community", "Moderate community discussions and comments"),
        ("solve_problems", "View and submit problem solutions"),
        ("learn", "Access learning modules and quizzes"),
        ("submit_code", "Run and submit code in IDE and problems"),
        ("join_contests", "Register and compete in contests"),
        ("participate_community", "Create discussions and post comments"),
    ]
    perm_map = {}
    for code, desc in perms_data:
        p = Permission.query.filter_by(code=code).first()
        if not p:
            p = Permission(code=code, description=desc)
            db.session.add(p)
            db.session.flush()
        perm_map[code] = p

    roles_spec = {
        "HOST": list(perm_map.keys()),
        "ADMIN": [
            "manage_problems",
            "manage_test_cases",
            "manage_lessons",
            "manage_students",
            "manage_contests",
            "view_analytics",
            "moderate_community",
            "solve_problems",
            "learn",
            "submit_code",
            "join_contests",
            "participate_community",
        ],
        "STUDENT": [
            "solve_problems",
            "learn",
            "submit_code",
            "join_contests",
            "participate_community",
        ],
    }
    role_desc = {
        "HOST": "Platform owner with full administrative and role management privileges.",
        "ADMIN": "Instructor or moderator managing problems, lessons, contests, and students.",
        "STUDENT": "Registered learner solving problems, taking courses, and joining contests.",
    }
    for r_name, p_codes in roles_spec.items():
        role = Role.query.filter_by(name=r_name).first()
        if not role:
            role = Role(name=r_name, description=role_desc[r_name])
            db.session.add(role)
            db.session.flush()
        role.permissions = [perm_map[c] for c in p_codes]
    db.session.commit()


def seed_languages():
    langs = [
        {
            "slug": "python",
            "name": "Python",
            "display_name": "Python 3",
            "judge0_id": 71,
            "monaco_language": "python",
            "file_extension": "py",
            "starter_template": "# Write your Python 3 solution here\n\ndef main():\n    pass\n\nif __name__ == '__main__':\n    main()\n",
            "is_enabled": True,
            "is_recommended": True,
            "has_curriculum": True,
            "sort_order": 1,
        },
        {
            "slug": "c",
            "name": "C",
            "display_name": "C (GCC)",
            "judge0_id": 50,
            "monaco_language": "c",
            "file_extension": "c",
            "starter_template": "#include <stdio.h>\n\nint main(void) {\n    // Write your C solution here\n    return 0;\n}\n",
            "is_enabled": True,
            "is_recommended": False,
            "has_curriculum": False,
            "sort_order": 2,
        },
        {
            "slug": "cpp",
            "name": "C++",
            "display_name": "C++ (GCC)",
            "judge0_id": 54,
            "monaco_language": "cpp",
            "file_extension": "cpp",
            "starter_template": "#include <iostream>\nusing namespace std;\n\nint main() {\n    // Write your C++ solution here\n    return 0;\n}\n",
            "is_enabled": True,
            "is_recommended": False,
            "has_curriculum": False,
            "sort_order": 3,
        },
        {
            "slug": "java",
            "name": "Java",
            "display_name": "Java (OpenJDK)",
            "judge0_id": 62,
            "monaco_language": "java",
            "file_extension": "java",
            "starter_template": "import java.util.*;\n\npublic class Main {\n    public static void main(String[] args) {\n        // Write your Java solution here\n    }\n}\n",
            "is_enabled": True,
            "is_recommended": False,
            "has_curriculum": False,
            "sort_order": 4,
        },
        {
            "slug": "javascript",
            "name": "JavaScript",
            "display_name": "JavaScript (Node.js)",
            "judge0_id": 63,
            "monaco_language": "javascript",
            "file_extension": "js",
            "starter_template": "const fs = require('fs');\nconst input = fs.readFileSync(0, 'utf8').trim();\n// Write your JavaScript solution here\n",
            "is_enabled": True,
            "is_recommended": False,
            "has_curriculum": False,
            "sort_order": 5,
        },
    ]
    for item in langs:
        obj = Language.query.filter_by(slug=item["slug"]).first()
        if not obj:
            db.session.add(Language(**item))
    db.session.commit()


def seed_categories():
    categories = [
        ("variables-and-data-types", "Variables and Data Types", "Primitives, casting, and basic I/O."),
        ("operators", "Operators", "Arithmetic, relational, bitwise, and logical operators."),
        ("conditional-statements", "Conditional Statements", "Branching with if, elif, and else."),
        ("loops", "Loops", "Iteration with for and while loops."),
        ("number-problems", "Number Problems", "Digits, primes, palindromes, and mathematical sequences."),
        ("pattern-programming", "Pattern Programming", "Grid, triangle, and pyramid formatting challenges."),
        ("arrays-and-lists", "Arrays and Lists", "Indexing, slicing, scanning, and array transforms."),
        ("strings", "Strings", "String manipulation, counting, and character analysis."),
        ("functions", "Functions", "Modular decomposition and reusable helpers."),
        ("recursion", "Recursion", "Recursive base cases and divide-and-conquer thinking."),
        ("searching", "Searching", "Linear search, binary search, and boundary conditions."),
        ("sorting", "Sorting", "Ordering collections and custom sorting logic."),
        ("data-structures", "Data Structures", "Stacks, queues, hash maps, and sets."),
        ("algorithms", "Algorithms", "Two pointers, sliding window, Kadane's algorithm, and DP."),
    ]
    for idx, (slug, name, desc) in enumerate(categories, start=1):
        if not ProblemCategory.query.filter_by(slug=slug).first():
            db.session.add(ProblemCategory(slug=slug, name=name, description=desc, sort_order=idx))
    db.session.commit()


def seed_achievements():
    items = [
        ("first-problem-solved", "First Problem Solved", "Submit your first accepted coding solution.", "check-circle", "problems_solved", 1, 1),
        ("10-problems-solved", "10 Problems Solved", "Solve 10 unique problems across any topic.", "zap", "problems_solved", 10, 2),
        ("50-problems-solved", "50 Problems Solved", "Solve 50 unique coding challenges.", "award", "problems_solved", 50, 3),
        ("100-problems-solved", "100 Problems Solved", "Reach the milestone of 100 accepted problems.", "trophy", "problems_solved", 100, 4),
        ("7-day-coding-streak", "7-Day Coding Streak", "Solve at least one problem for 7 consecutive days.", "flame", "streak_days", 7, 5),
        ("30-day-coding-streak", "30-Day Coding Streak", "Maintain a 30-day daily problem-solving streak.", "sun", "streak_days", 30, 6),
        ("first-contest-completed", "First Contest Completed", "Solve a problem inside an official Codexing contest.", "flag", "contests_completed", 1, 7),
        ("problem-master", "Problem Master", "Solve 15+ problems including at least 3 Hard challenges.", "crown", "problem_master", 15, 8),
        ("aptitude-starter", "Aptitude Explorer", "Answer 10 aptitude questions correctly.", "brain", "aptitude_solved", 10, 9),
        ("aptitude-topic-finisher", "Topic Finisher", "Complete 5 placement aptitude topics.", "book-open", "aptitude_topics_completed", 5, 10),
        ("aptitude-mock-ace", "Mock Test Ace", "Score at least 75% accuracy in a mixed or timed mock test.", "award", "aptitude_mock_passed", 75, 11),
        ("aptitude-7-day-streak", "Aptitude Streak", "Maintain a 7-day daily aptitude practice streak.", "flame", "aptitude_streak_days", 7, 12),
    ]
    for slug, title, desc, icon, ctype, cval, order in items:
        if not Achievement.query.filter_by(slug=slug).first():
            db.session.add(
                Achievement(
                    slug=slug,
                    title=title,
                    description=desc,
                    icon_name=icon,
                    criteria_type=ctype,
                    criteria_value=cval,
                    sort_order=order,
                )
            )
    db.session.commit()


def seed_platform_settings_and_invites():
    defaults = {
        "registration_mode": "invite_or_approval",
        "default_easy_xp": "10",
        "default_medium_xp": "20",
        "default_hard_xp": "30",
        "daily_bonus_xp": "10",
    }
    for key, val in defaults.items():
        if not db.session.get(PlatformSetting, key):
            db.session.add(PlatformSetting(key=key, value=val))

    default_code = (current_app.config.get("DEFAULT_INVITE_CODE") or "CREW-2026").strip().upper()
    if not Invitation.query.filter_by(code=default_code).first():
        db.session.add(
            Invitation(
                code=default_code,
                note="Initial private community invitation code",
                max_uses=None,
                is_active=True,
            )
        )
    db.session.commit()


def seed_host_and_demo_users(include_demo_users: bool = True):
    host_role = Role.query.filter_by(name="HOST").first()
    student_role = Role.query.filter_by(name="STUDENT").first()
    py_lang = Language.query.filter_by(slug="python").first()

    host_email = normalize_email(current_app.config.get("HOST_EMAIL") or "host@codexing.local")
    host = User.query.filter_by(email=host_email).first()
    if not host and host_role:
        host = User(
            full_name=current_app.config.get("HOST_NAME") or "Madhav",
            email=host_email,
            password_hash=hash_password(current_app.config.get("HOST_PASSWORD") or "ChangeMeHost123!"),
            role_id=host_role.id,
            status="active",
            email_verified=True,
            email_verified_at=utcnow(),
            onboarding_completed=True,
            preferred_language_id=py_lang.id if py_lang else None,
            avatar_color="#3b82f6",
        )
        db.session.add(host)
        db.session.flush()
        if py_lang:
            db.session.add(UserLanguage(user_id=host.id, language_id=py_lang.id, is_primary=True))

    if include_demo_users and student_role:
        demo_accounts = [
            ("Aarav Sharma (Demo)", "aarav.demo@codexing.local", "#10b981"),
            ("Diya Nair (Demo)", "diya.demo@codexing.local", "#8b5cf6"),
            ("Rohan Verma (Demo)", "rohan.demo@codexing.local", "#f59e0b"),
        ]
        for name, email, color in demo_accounts:
            if not User.query.filter_by(email=email).first():
                u = User(
                    full_name=name,
                    email=email,
                    password_hash=hash_password("DemoStudent123!"),
                    role_id=student_role.id,
                    status="active",
                    email_verified=True,
                    email_verified_at=utcnow(),
                    onboarding_completed=True,
                    preferred_language_id=py_lang.id if py_lang else None,
                    avatar_color=color,
                    is_demo=True,
                )
                db.session.add(u)
                db.session.flush()
                if py_lang:
                    db.session.add(UserLanguage(user_id=u.id, language_id=py_lang.id, is_primary=True))
    db.session.commit()
    return host


def seed_sample_contest_and_community(host: User | None):
    if Contest.query.count() == 0:
        now = utcnow()
        probs = Problem.query.filter_by(status="published").order_by(Problem.id).limit(4).all()
        if probs:
            weekly = Contest(
                title="Codexing Weekly Sprint #1",
                slug="codexing-weekly-sprint-1",
                description="A friendly 2-hour sprint covering fundamentals, strings, and array problem solving.",
                start_time=now - timedelta(minutes=15),
                end_time=now + timedelta(days=7),
                created_by_id=host.id if host else None,
            )
            db.session.add(weekly)
            db.session.flush()
            for idx, p in enumerate(probs[:3], start=1):
                db.session.add(ContestProblem(contest_id=weekly.id, problem_id=p.id, points=100 * idx, sort_order=idx))
            if host:
                db.session.add(ContestParticipant(contest_id=weekly.id, user_id=host.id))

            upcoming = Contest(
                title="Python Foundations Cup",
                slug="python-foundations-cup",
                description="Upcoming weekend contest featuring loops, patterns, and searching problems.",
                start_time=now + timedelta(days=3),
                end_time=now + timedelta(days=3, hours=2),
                created_by_id=host.id if host else None,
            )
            db.session.add(upcoming)
            db.session.flush()
            for idx, p in enumerate(probs[1:4], start=1):
                db.session.add(ContestProblem(contest_id=upcoming.id, problem_id=p.id, points=100 * idx, sort_order=idx))

    if Discussion.query.count() == 0 and host:
        db.session.add(
            Discussion(
                author_id=host.id,
                category="general",
                title="Welcome to Codexing! Read this before your first submission",
                body=(
                    "Welcome everyone! Start in the Learn path if you are new to Python, or jump straight into "
                    "Problems sorted by Easy difficulty. Remember: your code reads inputs from standard input (`input()`), "
                    "and solutions are graded against both public and hidden test cases."
                ),
                is_pinned=True,
            )
        )
    if ActivityFeed.query.count() == 0 and host:
        db.session.add(
            ActivityFeed(
                user_id=host.id,
                activity_type="contest_joined",
                title="Codexing Weekly Sprint #1 is live",
                description="Register in Contests and test your problem-solving speed.",
                link="/contests/codexing-weekly-sprint-1",
            )
        )
    db.session.commit()


def seed_all(include_demo_users: bool = True) -> dict:
    seed_roles_and_permissions()
    seed_languages()
    seed_categories()
    seed_achievements()
    seed_platform_settings_and_invites()
    host = seed_host_and_demo_users(include_demo_users=include_demo_users)
    problems_count = seed_problems(author_id=host.id if host else None)
    lessons_count = seed_lessons()

    from app.seeds.aptitude.seed_aptitude import (
        get_or_create_daily_aptitude_challenge,
        seed_aptitude,
    )

    aptitude_counts = seed_aptitude()
    seed_sample_contest_and_community(host)

    # Ensure today's daily challenges are created
    from app.services.daily_service import get_or_create_todays_challenge

    get_or_create_todays_challenge()
    get_or_create_daily_aptitude_challenge()

    return {
        "roles": Role.query.count(),
        "languages": Language.query.count(),
        "categories": ProblemCategory.query.count(),
        "problems": problems_count,
        "lessons": lessons_count,
        "aptitude_categories": aptitude_counts["categories"],
        "aptitude_modules": aptitude_counts["modules"],
        "aptitude_topics": aptitude_counts["topics"],
        "aptitude_questions": aptitude_counts["questions"],
        "achievements": Achievement.query.count(),
        "users": User.query.count(),
    }
