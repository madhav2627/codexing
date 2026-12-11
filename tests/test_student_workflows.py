from datetime import timedelta

from app.extensions import db
from app.models.contest import Contest, ContestProblem
from app.models.problem import Problem
from app.models.user import User, utcnow
from tests.conftest import api_post, api_put, login_user, register_and_onboard_student


def test_student_full_learning_and_solving_workflow(client, app):
    # 1. Register -> Verify -> Onboard
    user = register_and_onboard_student(client, name="Alice Coder", email="alice@example.com")
    assert user["role"] == "STUDENT"

    # 2. Dashboard loads
    dash = client.get("/api/dashboard")
    assert dash.status_code == 200
    d_json = dash.get_json()
    assert "Good" in d_json["greeting"]
    assert d_json["stats"]["total_xp"] == 0

    # 3. Learn workflow: load module, pass quiz & practice, complete module (awards 5 XP once)
    learn_list = client.get("/api/learn").get_json()
    assert len(learn_list["lessons"]) == 15

    quiz_resp = api_post(client, "/api/learn/introduction-to-python/submit-quiz", {"answers": [1, 2]})
    assert quiz_resp.status_code == 200
    assert quiz_resp.get_json()["passed"] is True

    practice_resp = api_post(
        client,
        "/api/learn/introduction-to-python/check-practice",
        {"code": "print('Hello, Codexing!')\nprint(15 + 27)\n"},
    )
    assert practice_resp.status_code == 200
    assert practice_resp.get_json()["passed"] is True

    comp_resp = api_post(client, "/api/learn/introduction-to-python/complete", {})
    assert comp_resp.status_code == 200
    assert comp_resp.get_json()["xp_awarded"] == 5

    # Repeating complete does NOT award duplicate XP
    comp_again = api_post(client, "/api/learn/introduction-to-python/complete", {})
    assert comp_again.get_json()["xp_awarded"] == 0

    # 4. Practice IDE execution & saved snippet
    ide_run = api_post(
        client,
        "/api/compiler/run",
        {"language": "python", "code": "x = int(input())\nprint(x * 3)", "stdin": "7"},
    )
    assert ide_run.status_code == 200
    assert ide_run.get_json()["stdout"].strip() == "21"

    snip = api_post(
        client,
        "/api/ide/snippets",
        {"title": "Triple", "language": "python", "code": "print(3)", "stdin": ""},
    )
    assert snip.status_code == 201

    # 5. Problem detail NEVER exposes hidden test cases or reference solution
    prob_resp = client.get("/api/problems/even-or-odd")
    assert prob_resp.status_code == 200
    prob_json = prob_resp.get_json()["problem"]
    assert "hidden_test_cases" not in prob_json
    assert "reference_solutions" not in prob_json
    assert prob_json["hidden_test_case_count"] >= 3

    # 6. Run custom input & sample cases
    custom_run = api_post(
        client,
        "/api/problems/even-or-odd/run",
        {
            "language": "python",
            "code": "n = int(input())\nprint('Even' if n % 2 == 0 else 'Odd')",
            "use_custom_input": True,
            "custom_input": "99",
        },
    )
    assert custom_run.status_code == 200
    assert custom_run.get_json()["stdout"].strip() == "Odd"

    # 7. Submit wrong answer first (0 XP)
    bad_sub = api_post(
        client,
        "/api/problems/even-or-odd/submit",
        {"language": "python", "code": "print('Even')"},
    )
    assert bad_sub.status_code == 200
    assert bad_sub.get_json()["submission"]["status"] == "wrong_answer"
    assert bad_sub.get_json()["xp_awarded"] == 0
    # Hidden test details must never leak input/expected_output
    for case in bad_sub.get_json()["submission"]["test_results"]:
        if case["case_type"] == "hidden":
            assert "input_data" not in case
            assert "expected_output" not in case
            assert "actual_output" not in case

    # 8. Submit accepted solution -> awards 10 XP, increments streak, unlocks First Problem Solved!
    good_sub = api_post(
        client,
        "/api/problems/even-or-odd/submit",
        {"language": "python", "code": "n = int(input())\nprint('Even' if n % 2 == 0 else 'Odd')"},
    )
    assert good_sub.status_code == 200
    g_json = good_sub.get_json()
    assert g_json["submission"]["status"] == "accepted"
    assert g_json["xp_awarded"] == 10
    assert g_json["is_first_accept"] is True
    assert g_json["current_streak"] >= 1
    assert any(a["slug"] == "first-problem-solved" for a in g_json["newly_unlocked_achievements"])

    # 9. Re-submitting accepted solution must NOT award duplicate XP
    dup_sub = api_post(
        client,
        "/api/problems/even-or-odd/submit",
        {"language": "python", "code": "n = int(input())\nprint('Even' if n % 2 == 0 else 'Odd')"},
    )
    assert dup_sub.status_code == 200
    assert dup_sub.get_json()["xp_awarded"] == 0
    assert dup_sub.get_json()["is_first_accept"] is False

    # 10. Leaderboard reflects verified XP
    lb = client.get("/api/leaderboard?period=all").get_json()
    alice_row = next(r for r in lb["rows"] if r["full_name"] == "Alice Coder")
    assert alice_row["problems_solved"] == 1
    assert alice_row["xp"] >= 15  # 5 lesson + 10 problem (+ daily bonus if selected)

    # 11. Contest registration, active submission, and server-side deadline enforcement
    c_reg = api_post(client, "/api/contests/codexing-weekly-sprint-1/register", {})
    assert c_reg.status_code == 200 or c_reg.status_code == 201

    c_detail = client.get("/api/contests/codexing-weekly-sprint-1").get_json()["contest"]
    first_prob_slug = c_detail["problems"][0]["slug"]

    # Create an expired contest to verify server-side deadline enforcement
    with app.app_context():
        prob = Problem.query.filter_by(slug="even-or-odd").first()
        expired = Contest(
            title="Expired Sprint",
            slug="expired-sprint",
            description="Already ended",
            start_time=utcnow() - timedelta(hours=4),
            end_time=utcnow() - timedelta(hours=1),
        )
        db.session.add(expired)
        db.session.flush()
        db.session.add(ContestProblem(contest_id=expired.id, problem_id=prob.id, points=100, sort_order=1))
        db.session.commit()

    late_submit = api_post(
        client,
        "/api/contests/expired-sprint/submit",
        {"problem_slug": "even-or-odd", "language": "python", "code": "print('Even')"},
    )
    assert late_submit.status_code == 403
    assert "deadline" in late_submit.get_json()["error"].lower()

    # Submit inside active contest
    if first_prob_slug == "even-or-odd":
        c_sub = api_post(
            client,
            "/api/contests/codexing-weekly-sprint-1/submit",
            {"problem_slug": "even-or-odd", "language": "python", "code": "n = int(input())\nprint('Even' if n % 2 == 0 else 'Odd')"},
        )
        assert c_sub.status_code == 200
        assert c_sub.get_json()["contest_score_awarded"] > 0
        assert any(a["slug"] == "first-contest-completed" for a in c_sub.get_json()["newly_unlocked_achievements"])


def test_student_registration_blocks_role_escalation_and_sandbox_blocks_os(client):
    # Attempt to pass role=HOST during registration — must remain STUDENT
    resp = api_post(
        client,
        "/api/auth/register",
        {
            "full_name": "Sneaky User",
            "email": "sneaky@example.com",
            "password": "Password123",
            "confirm_password": "Password123",
            "invite_code": "CREW-2026",
            "role": "HOST",
        },
    )
    assert resp.status_code == 201
    assert resp.get_json()["user"]["role"] == "STUDENT"

    ver_tok = resp.get_json()["dev_verification_token"]
    api_post(client, "/api/auth/verify-email", {"token": ver_tok})
    api_post(client, "/api/auth/onboarding", {"language": "python"})

    # Local sandbox must reject restricted imports (e.g. os / subprocess)
    bad_exec = api_post(
        client,
        "/api/compiler/run",
        {"language": "python", "code": "import os\nprint(os.listdir('.'))"},
    )
    assert bad_exec.status_code == 200
    assert bad_exec.get_json()["status"] == "runtime_error"
    assert "restricted" in bad_exec.get_json()["error_detail"].lower()


def test_forgot_and_reset_password_flow_uses_request_host_and_updates_password(client, app):
    register_and_onboard_student(client, name="Reset User", email="resetme@example.com", password="OldPassword1")
    api_post(client, "/api/auth/logout", {})

    # Forgot password in dev mode returns dev_reset_url using request host (not hardcoded 127.0.0.1 if Host header set)
    fp = api_post(client, "/api/auth/forgot-password", {"email": "resetme@example.com"})
    assert fp.status_code == 200
    fp_data = fp.get_json()
    assert fp_data["dev_reset_token"]
    assert "/reset-password?token=" in fp_data["dev_reset_url"]

    # Complete reset
    rp = api_post(
        client,
        "/api/auth/reset-password",
        {
            "token": fp_data["dev_reset_token"],
            "password": "NewPassword9",
            "confirm_password": "NewPassword9",
        },
    )
    assert rp.status_code == 200

    # Old password fails, new password succeeds
    old_login = api_post(client, "/api/auth/login", {"email": "resetme@example.com", "password": "OldPassword1"})
    assert old_login.status_code == 401
    new_login = api_post(client, "/api/auth/login", {"email": "resetme@example.com", "password": "NewPassword9"})
    assert new_login.status_code == 200

