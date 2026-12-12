from types import SimpleNamespace

from app.extensions import db
from app.models.aptitude import (
    AptitudeCategory,
    AptitudeDailyChallenge,
    AptitudeModule,
    AptitudeQuestion,
    AptitudeTopic,
)
from app.seeds.aptitude.seed_aptitude import seed_aptitude
from tests.conftest import api_patch, api_post, login_user, register_and_onboard_student


def test_aptitude_syllabus_completeness_and_idempotent_seeding(app, client):
    with app.app_context():
        assert AptitudeCategory.query.count() == 3
        assert AptitudeModule.query.count() == 15
        assert AptitudeTopic.query.count() == 112
        assert AptitudeQuestion.query.count() == 560

        # Re-running seed must be completely idempotent
        second = seed_aptitude()
        assert second == {
            "categories": 3,
            "modules": 15,
            "topics": 112,
            "questions": 560,
        }

    register_and_onboard_student(client, name="Syllabus User", email="syl@example.com")
    dash = client.get("/api/aptitude/dashboard")
    assert dash.status_code == 200
    payload = dash.get_json()
    assert payload["overview"]["total_topics"] == 112
    counts = {c["slug"]: c["topic_count"] for c in payload["categories"]}
    assert counts == {
        "quantitative-aptitude": 41,
        "logical-reasoning": 34,
        "verbal-ability": 37,
    }


def test_category_filters_concept_tracking_and_solution_masking(client):
    register_and_onboard_student(client, name="Learner A", email="learna@example.com")

    cat_resp = client.get("/api/aptitude/categories/quantitative-aptitude?search=Percentages&priority=core")
    assert cat_resp.status_code == 200
    cat_data = cat_resp.get_json()
    matched_titles = [t["title"] for m in cat_data["modules"] for t in m["topics"]]
    assert "Percentages" in matched_titles

    top_resp = client.get("/api/aptitude/topics/quant-percentages")
    assert top_resp.status_code == 200
    top_data = top_resp.get_json()
    topic = top_data["topic"]
    assert topic["definition"]
    assert len(topic["formulas_rules"]) >= 2
    assert len(topic["shortcuts"]) >= 1
    assert len(topic["solved_examples"]) >= 2
    assert len(topic["common_mistakes"]) >= 1
    assert len(topic["exam_tips"]) >= 1

    qs = top_data["questions"]
    assert len(qs) >= 5
    # Solutions must strictly stay hidden before attempt
    for q in qs:
        assert "correct_option_index" not in q
        assert "numerical_answer" not in q
        assert "explanation" not in q

    # Deterministic hint must work pre-submit without revealing solution key
    hint_resp = client.get(f"/api/aptitude/questions/{qs[0]['id']}/hint")
    assert hint_resp.status_code == 200
    assert hint_resp.get_json()["hint"]

    # Mark concept read
    read_resp = api_post(client, "/api/aptitude/topics/quant-percentages/concept-read", {})
    assert read_resp.status_code == 200
    assert read_resp.get_json()["progress"]["concept_read"] is True
    assert read_resp.get_json()["progress"]["status"] == "in_progress"


def test_mcq_numerical_scoring_anti_farming_and_badges(app, client):
    register_and_onboard_student(client, name="Solver A", email="solvera@example.com")

    with app.app_context():
        topic = AptitudeTopic.query.filter_by(slug="quant-percentages").first()
        mcq_q = AptitudeQuestion.query.filter_by(topic_id=topic.id, question_type="mcq").first()
        num_q = AptitudeQuestion.query.filter_by(topic_id=topic.id, question_type="numerical").first()
        assert mcq_q and num_q
        wrong_idx = (mcq_q.correct_option_index + 1) % len(mcq_q.options_json)
        correct_idx = mcq_q.correct_option_index
        correct_num = num_q.numerical_answer
        mcq_id = mcq_q.id
        num_id = num_q.id

    # Wrong MCQ attempt yields 0 points and reveals verified explanation
    r_wrong = api_post(
        client,
        f"/api/aptitude/questions/{mcq_id}/attempt",
        {"selected_option_index": wrong_idx, "time_spent_seconds": 14},
    )
    assert r_wrong.status_code == 200
    w_data = r_wrong.get_json()
    assert w_data["is_correct"] is False
    assert w_data["points_awarded"] == 0
    assert w_data["question"]["explanation"]

    # Retry and solve correctly -> awards XP, streak == 1, unlocks Aptitude Starter badge
    r_right = api_post(
        client,
        f"/api/aptitude/questions/{mcq_id}/attempt",
        {"selected_option_index": correct_idx, "time_spent_seconds": 9},
    )
    assert r_right.status_code == 200
    ok_data = r_right.get_json()
    assert ok_data["is_correct"] is True
    assert ok_data["points_awarded"] > 0
    first_pts = ok_data["points_awarded"]
    assert ok_data["total_points"] == first_pts
    assert ok_data["current_streak"] == 1
    assert isinstance(ok_data["unlocked_badges"], list)

    # Repeat attempt on same question must award ZERO extra XP (anti-farming)
    r_repeat = api_post(
        client,
        f"/api/aptitude/questions/{mcq_id}/attempt",
        {"selected_option_index": correct_idx, "time_spent_seconds": 3},
    )
    assert r_repeat.status_code == 200
    assert r_repeat.get_json()["points_awarded"] == 0
    assert r_repeat.get_json()["total_points"] == first_pts

    # Numerical invalid input rejected cleanly
    r_bad_num = api_post(
        client,
        f"/api/aptitude/questions/{num_id}/attempt",
        {"numerical_input": "not-a-number"},
    )
    assert r_bad_num.status_code == 400

    # Correct numerical answer accepted
    r_ok_num = api_post(
        client,
        f"/api/aptitude/questions/{num_id}/attempt",
        {"numerical_input": str(correct_num), "time_spent_seconds": 22},
    )
    assert r_ok_num.status_code == 200
    assert r_ok_num.get_json()["is_correct"] is True
    assert r_ok_num.get_json()["points_awarded"] > 0

    # Leaderboard includes real user with accumulated points
    lb = client.get("/api/aptitude/leaderboard").get_json()["leaderboard"]
    assert len(lb) >= 1
    assert lb[0]["full_name"] == "Solver A"


def test_timed_mock_session_isolation_grading_and_daily_retry(app, client):
    register_and_onboard_student(client, name="Mock User", email="mockuser@example.com")

    # Create 12-question timed mock across all 3 categories
    create_resp = api_post(
        client,
        "/api/aptitude/sessions",
        {
            "mode": "timed_mock",
            "question_count": 12,
            "time_limit_minutes": 20,
            "difficulty": "mixed",
        },
    )
    assert create_resp.status_code == 201
    sess_payload = create_resp.get_json()
    sid = sess_payload["session"]["id"]
    qs = sess_payload["questions"]
    assert len(qs) == 12
    assert all("correct_option_index" not in q and "numerical_answer" not in q for q in qs)

    # Fetch keys directly from DB to prepare an authentic 9/12 submission
    choices = {}
    with app.app_context():
        for idx, q_item in enumerate(qs):
            db_q = db.session.get(AptitudeQuestion, q_item["id"])
            if idx < 9:
                if db_q.question_type == "numerical":
                    choices[str(db_q.id)] = {"numerical_input": str(db_q.numerical_answer)}
                else:
                    choices[str(db_q.id)] = {"selected_option_index": db_q.correct_option_index}
            elif idx == 9 and db_q.question_type == "mcq":
                choices[str(db_q.id)] = {
                    "selected_option_index": (db_q.correct_option_index + 1) % len(db_q.options_json)
                }

    # Save mid-test checkpoint
    patch_resp = api_patch(
        client,
        f"/api/aptitude/sessions/{sid}/state",
        {"choices": choices, "marked": [qs[0]["id"]], "time_taken_seconds": 300},
    )
    assert patch_resp.status_code == 200

    # Submit test
    sub_resp = api_post(
        client,
        f"/api/aptitude/sessions/{sid}/submit",
        {"choices": choices, "marked": [qs[0]["id"]], "time_taken_seconds": 420},
    )
    assert sub_resp.status_code == 200
    rep = sub_resp.get_json()
    assert rep["session"]["status"] == "submitted"
    assert rep["session"]["correct_count"] == 9
    assert rep["session"]["accuracy_pct"] == 75.0
    assert len(rep["session"]["report"]["section_breakdown"]) == 3
    assert all("explanation" in q for q in rep["questions"])
    assert any(b["slug"] == "aptitude-mock-ace" for b in rep["unlocked_badges"])
    pts_first = rep["session"]["points_awarded"]
    assert pts_first > 0

    # Re-submit same session must stay idempotent
    re_sub = api_post(client, f"/api/aptitude/sessions/{sid}/submit", {"choices": choices})
    assert re_sub.status_code == 200
    assert re_sub.get_json()["session"]["points_awarded"] == pts_first

    # Retryable Daily Challenge test
    dc_resp = api_post(client, "/api/aptitude/sessions", {"mode": "daily_challenge"})
    assert dc_resp.status_code == 201
    dc_sess = dc_resp.get_json()
    dc_id = dc_sess["session"]["id"]
    dc_qs = dc_sess["questions"]
    assert len(dc_qs) == 3

    # Submit 0/3 first (incomplete -> stays retryable!)
    dc_fail = api_post(
        client,
        f"/api/aptitude/sessions/{dc_id}/submit",
        {"choices": {}, "time_taken_seconds": 15},
    )
    assert dc_fail.status_code == 200
    dash1 = client.get("/api/aptitude/dashboard").get_json()
    assert dash1["daily_challenge"]["completed"] is False
    assert dash1["daily_challenge"]["attempts_count"] == 1

    # Retry and solve all 3 cleanly -> unlocks completion & bonus
    dc_retry = api_post(client, "/api/aptitude/sessions", {"mode": "daily_challenge"}).get_json()
    perfect_choices = {}
    with app.app_context():
        daily_row = AptitudeDailyChallenge.query.first()
        assert daily_row is not None
        for q_item in dc_retry["questions"]:
            db_q = db.session.get(AptitudeQuestion, q_item["id"])
            if db_q.question_type == "numerical":
                perfect_choices[str(db_q.id)] = {"numerical_input": str(db_q.numerical_answer)}
            else:
                perfect_choices[str(db_q.id)] = {"selected_option_index": db_q.correct_option_index}

    dc_pass = api_post(
        client,
        f"/api/aptitude/sessions/{dc_retry['session']['id']}/submit",
        {"choices": perfect_choices, "time_taken_seconds": 90},
    )
    assert dc_pass.status_code == 200
    assert dc_pass.get_json()["session"]["correct_count"] == 3
    dash2 = client.get("/api/aptitude/dashboard").get_json()
    assert dash2["daily_challenge"]["completed"] is True
    assert dash2["daily_challenge"]["attempts_count"] == 2

    # Second student cannot inspect first student's session
    api_post(client, "/api/auth/logout", {})
    register_and_onboard_student(client, name="Other User", email="otheru@example.com")
    unauth = client.get(f"/api/aptitude/sessions/{sid}")
    assert unauth.status_code == 404


def test_ai_assistant_honest_disabled_and_cheat_guard(app, client, monkeypatch):
    register_and_onboard_student(client, name="AI User", email="aiuser@example.com")

    with app.app_context():
        q = AptitudeQuestion.query.first()
        qid = q.id
        tslug = q.topic.slug
        ans_idx = q.correct_option_index

    # Unconfigured key must never fake AI output
    st_off = client.get("/api/aptitude/ai/status").get_json()
    assert st_off["configured"] is False
    ask_off = api_post(
        client,
        "/api/aptitude/ai/ask",
        {"mode": "concept", "topic_slug": tslug},
    )
    assert ask_off.status_code == 503
    assert ask_off.get_json()["configured"] is False

    # Configure key and mock google-genai SDK Client
    app.config["GEMINI_API_KEY"] = "test-key-123"
    assert client.get("/api/aptitude/ai/status").get_json()["configured"] is True

    class FakeGenAIClient:
        def __init__(self, **kwargs):
            self.models = SimpleNamespace(
                generate_content=lambda **kw: SimpleNamespace(
                    text="Step-by-step grounded guidance.",
                    candidates=[],
                )
            )

        def close(self):
            pass

    monkeypatch.setattr("app.services.ai_providers.genai.Client", FakeGenAIClient)

    # Pre-attempt 'explain' must be blocked (403), while 'hint' is permitted
    cheat_try = api_post(
        client,
        "/api/aptitude/ai/ask",
        {"mode": "explain", "topic_slug": tslug, "question_id": qid},
    )
    assert cheat_try.status_code == 403

    hint_ok = api_post(
        client,
        "/api/aptitude/ai/ask",
        {"mode": "hint", "topic_slug": tslug, "question_id": qid},
    )
    assert hint_ok.status_code == 200
    assert "guidance" in hint_ok.get_json()["reply"]

    # After attempting question, explain/shortcut unlocks cleanly
    api_post(
        client,
        f"/api/aptitude/questions/{qid}/attempt",
        {"selected_option_index": ans_idx},
    )
    explain_ok = api_post(
        client,
        "/api/aptitude/ai/ask",
        {"mode": "explain", "topic_slug": tslug, "question_id": qid},
    )
    assert explain_ok.status_code == 200


def test_admin_expandable_aptitude_endpoints(client):
    register_and_onboard_student(client, name="Regular User", email="reguser@example.com")

    # Student blocked from admin creation
    denied = api_post(
        client,
        "/api/aptitude/admin/topics",
        {"category_slug": "quantitative-aptitude", "module_code": "A", "slug": "t1", "title": "T1"},
    )
    assert denied.status_code == 403

    # HOST creates a new topic + new question seamlessly
    api_post(client, "/api/auth/logout", {})
    login_user(client, "host@codexing.local", "ChangeMeHost123!")

    top_create = api_post(
        client,
        "/api/aptitude/admin/topics",
        {
            "category_slug": "quantitative-aptitude",
            "module_code": "A",
            "slug": "custom-modular-arithmetic",
            "title": "Modular Arithmetic Extensions",
            "summary": "Wilson theorem and CRT practice.",
            "priority_level": "Advanced",
            "definition": "Modular congruence foundations.",
            "formulas_rules": ["(p-1)! mod p = p - 1"],
            "step_by_step_method": "Reduce bases mod p.",
            "shortcuts": ["Use Fermat Little Theorem"],
            "solved_examples": [
                {"title": "Ex 1", "question": "2^6 mod 7", "solution_steps": "FLT -> 1", "answer": "1"}
            ],
            "common_mistakes": [{"mistake": "Non-prime mod", "fix": "Verify gcd"}],
            "exam_tips": ["Check coprime divisor first."],
        },
    )
    assert top_create.status_code == 201

    q_create = api_post(
        client,
        "/api/aptitude/admin/questions",
        {
            "topic_slug": "custom-modular-arithmetic",
            "question_type": "numerical",
            "difficulty": "hard",
            "prompt": "Find 4! mod 5.",
            "numerical_answer": 4,
            "explanation": "By Wilson theorem, (5-1)! = 24 ≡ 4 (mod 5).",
            "hint": "Recall (p-1)! mod p for prime p.",
        },
    )
    assert q_create.status_code == 201
    assert q_create.get_json()["question"]["numerical_answer"] == 4
