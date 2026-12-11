import json

from tests.conftest import (
    api_delete,
    api_patch,
    api_post,
    api_put,
    login_user,
    register_and_onboard_student,
)


def test_normal_student_blocked_from_all_admin_routes(client):
    register_and_onboard_student(client, name="Normal Student", email="norm@example.com")

    assert client.get("/api/admin/overview").status_code == 403
    assert client.get("/api/admin/problems").status_code == 403
    assert client.get("/api/admin/students").status_code == 403
    assert client.get("/api/admin/analytics").status_code == 403
    assert api_post(client, "/api/admin/problems", {"title": "Hack"}).status_code == 403
    assert client.get("/admin", follow_redirects=False).status_code in (302, 403)


def test_host_admin_problem_import_student_suspension_and_rbac(client, app):
    # Register a student first
    stu = register_and_onboard_student(client, name="Bob Student", email="bob@example.com")

    # Logout student, login as seeded HOST
    api_post(client, "/api/auth/logout", {})
    login_user(client, "host@codexing.local", "ChangeMeHost123!")

    # 1. Admin overview & analytics
    assert client.get("/api/admin/overview").status_code == 200
    assert client.get("/api/admin/analytics").status_code == 200

    # 2. Create problem with public & hidden cases as draft, test ref solution, publish
    create_res = api_post(
        client,
        "/api/admin/problems",
        {
            "title": "Double Integer",
            "category": "Operators",
            "language": "python",
            "difficulty": "easy",
            "xp_reward": 15,
            "status": "draft",
            "case_study": "Doubles sensor values.",
            "description": "Read integer N and print 2*N.",
            "input_format": "Integer N",
            "output_format": "2*N",
            "constraints": "-1000 <= N <= 1000",
            "public_test_cases": [{"input_data": "5", "expected_output": "10"}],
            "hidden_test_cases": [{"input_data": "-3", "expected_output": "-6"}],
            "reference_solution_code": "print(int(input()) * 2)",
        },
    )
    assert create_res.status_code == 201
    pid = create_res.get_json()["problem"]["id"]

    # Test reference solution via admin endpoint
    test_ref = api_post(client, f"/api/admin/problems/{pid}/test-reference", {})
    assert test_ref.status_code == 200
    assert test_ref.get_json()["evaluation"]["status"] == "accepted"

    # Publish problem
    pub = api_patch(client, f"/api/admin/problems/{pid}/status", {"status": "published"})
    assert pub.status_code == 200
    assert pub.get_json()["status"] == "published"

    # Duplicate problem
    dup = api_post(client, f"/api/admin/problems/{pid}/duplicate", {})
    assert dup.status_code == 201

    # 3. Bulk import preview & validation (one valid, one missing fields) + commit
    batch = [
        {
            "title": "Triple Integer",
            "category": "Operators",
            "language": "python",
            "difficulty": "easy",
            "status": "published",
            "description": "Print 3*N",
            "public_test_cases": [{"input_data": "4", "expected_output": "12"}],
            "hidden_test_cases": [{"input_data": "0", "expected_output": "0"}],
            "reference_solution_code": "print(int(input()) * 3)",
        },
        {
            "title": "Broken Import",
            "category": "Operators",
            "language": "python",
            "difficulty": "easy",
            "description": "",
            "public_test_cases": [],
            "hidden_test_cases": [],
        },
    ]
    prev = api_post(
        client,
        "/api/admin/problems/import/preview",
        {"format": "json", "content": json.dumps(batch)},
    )
    assert prev.status_code == 200
    p_json = prev.get_json()["preview"]
    assert p_json["valid_count"] == 1
    assert p_json["error_count"] == 1

    commit = api_post(
        client,
        "/api/admin/problems/import/commit",
        {"records": [batch[0]]},
    )
    assert commit.status_code == 201
    assert commit.get_json()["result"]["imported_count"] == 1

    # Export JSON includes hidden test cases for admins
    exp = client.get("/api/admin/problems/export")
    assert exp.status_code == 200
    assert "Triple Integer" in exp.get_data(as_text=True)

    # 4. Promote Bob to ADMIN (HOST only), verify ADMIN cannot promote/demote roles!
    role_resp = api_patch(client, f"/api/admin/students/{stu['id']}/role", {"role": "ADMIN"})
    assert role_resp.status_code == 200

    api_post(client, "/api/auth/logout", {})
    login_user(client, "bob@example.com", "Password123")
    # ADMIN can view admin problems, but CANNOT promote/demote roles or edit HOST settings
    assert client.get("/api/admin/problems").status_code == 200
    assert api_patch(client, f"/api/admin/students/{stu['id']}/role", {"role": "HOST"}).status_code == 403
    assert api_put(client, "/api/admin/settings", {"registration_mode": "open"}).status_code == 403

    # 5. HOST generates a one-time reset link for Bob, then suspends Bob -> Bob cannot log in
    api_post(client, "/api/auth/logout", {})
    login_user(client, "host@codexing.local", "ChangeMeHost123!")

    reset_link_res = api_post(client, f"/api/admin/students/{stu['id']}/reset-link", {})
    assert reset_link_res.status_code == 200
    assert "/reset-password?token=" in reset_link_res.get_json()["reset_url"]

    susp = api_patch(client, f"/api/admin/students/{stu['id']}/status", {"status": "suspended"})
    assert susp.status_code == 200

    api_post(client, "/api/auth/logout", {})
    bob_login = api_post(client, "/api/auth/login", {"email": "bob@example.com", "password": "Password123"})
    assert bob_login.status_code == 403
