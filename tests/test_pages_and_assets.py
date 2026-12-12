from tests.conftest import api_post, login_user, register_and_onboard_student


def test_static_assets_available(client):
    health = client.get("/healthz")
    assert health.status_code == 200
    assert health.get_json()["status"] == "ok"

    for asset in [
        "/static/css/app.css",
        "/static/js/core.js",
        "/static/js/aptitude.js",
        "/static/js/aptitude_admin.js",
        "/static/js/monaco-helper.js",
        "/static/vendor/monaco/vs/loader.js",
        "/static/vendor/chartjs/chart.umd.js",
        "/static/manifest.webmanifest",
        "/static/icons/codexing-icon.svg",
        "/static/icons/codexing-logo.png",
        "/static/icons/codexing-icon-192.png",
        "/static/icons/codexing-icon-512.png",
    ]:
        resp = client.get(asset)
        assert resp.status_code == 200, f"Missing static asset {asset}"
        assert len(resp.data) > 100


def test_all_public_student_and_admin_pages_render_cleanly(client):
    # Public auth pages
    for url in ["/login", "/register", "/forgot-password", "/reset-password?token=abc"]:
        resp = client.get(url)
        assert resp.status_code == 200, f"Failed rendering {url}"

    # Register & onboard student
    register_and_onboard_student(client, name="Page Tester", email="pages@example.com")

    # All 9+ dedicated student pages render 200 and DO NOT contain Admin Panel links
    student_pages = [
        "/dashboard",
        "/learn",
        "/learn/introduction-to-python",
        "/problems",
        "/problems/even-or-odd",
        "/aptitude",
        "/aptitude/category/quantitative-aptitude",
        "/aptitude/topic/quant-percentages",
        "/ide",
        "/contests",
        "/contests/codexing-weekly-sprint-1",
        "/daily-challenge",
        "/leaderboard",
        "/community",
        "/notifications",
        "/profile",
        "/settings",
    ]
    for url in student_pages:
        resp = client.get(url)
        assert resp.status_code == 200, f"Student page {url} returned {resp.status_code}"
        html = resp.get_data(as_text=True)
        assert "Admin Panel" not in html, f"Student page {url} leaked Admin Panel nav!"
        assert 'href="/aptitude"' in html
        assert ">NEW<" in html

    # Student cannot access any admin page
    admin_pages = [
        "/admin",
        "/admin/problems",
        "/admin/problems/new",
        "/admin/problems/1/edit",
        "/admin/problems/import",
        "/admin/learn",
        "/admin/test-cases",
        "/admin/students",
        "/admin/contests",
        "/admin/aptitude",
        "/admin/aptitude/syllabus",
        "/admin/aptitude/questions",
        "/admin/aptitude/import",
        "/admin/aptitude/mocks",
        "/admin/aptitude/daily",
        "/admin/aptitude/ai-settings",
        "/admin/aptitude/analytics",
        "/admin/analytics",
        "/admin/settings",
    ]
    for url in admin_pages:
        resp = client.get(url, follow_redirects=False)
        assert resp.status_code in (302, 403), f"Student accessed admin page {url}!"

    # Login as HOST and verify all admin pages render 200 with Admin Panel navigation
    api_post(client, "/api/auth/logout", {})
    login_user(client, "host@codexing.local", "ChangeMeHost123!")

    for url in admin_pages:
        resp = client.get(url)
        assert resp.status_code == 200, f"Admin page {url} returned {resp.status_code}"
        html = resp.get_data(as_text=True)
        assert "Admin Panel" in html
        assert "Aptitude Management" in html
