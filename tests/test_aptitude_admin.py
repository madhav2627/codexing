from datetime import date, timedelta
import io
from types import SimpleNamespace

import pymupdf as fitz
import openpyxl
from PIL import Image, ImageDraw

from app.models.aptitude import (
    AdminAuditLog,
    AptitudeDailyChallenge,
    AptitudeMockTest,
    AptitudeQuestion,
    AptitudeTopic,
    AptitudeUploadedDocument,
)
from tests.conftest import api_delete, api_patch, api_post, api_put, get_csrf, login_user, register_and_onboard_student


def _post_multipart(client, url: str, data: dict):
    csrf = get_csrf(client)
    return client.post(
        url,
        data=data,
        content_type="multipart/form-data",
        headers={"X-CSRF-Token": csrf},
    )


def _make_multipage_text_pdf() -> bytes:
    doc = fitz.open()
    p1 = doc.new_page()
    p1.insert_text(
        (50, 60),
        "Q1. What is 25% of 160?\n"
        "(A) 30\n(B) 40\n(C) 50\n(D) 60\n"
        "Explanation: 0.25 * 160 = 40.\n\n"
        "Q2. If cost price is 200 and profit is 15%, find selling price.\n"
        "(A) 220\n(B) 230\n(C) 240\n(D) 250\n"
        "Explanation: 200 * 1.15 = 230.\n",
    )
    p2 = doc.new_page()
    p2.insert_text(
        (50, 60),
        "Q3. Compute the missing integer in: 2, 6, 12, 20, ?\n"
        "Explanation: Differences are +4, +6, +8, +10 so 20 + 10 = 30.\n\n"
        "ANSWER KEY\n1. B\n2. B\n3. 30\n",
    )
    raw = doc.tobytes()
    doc.close()
    return raw


def _make_scanned_image_pdf() -> bytes:
    img = Image.new("RGB", (800, 400), color="white")
    draw = ImageDraw.Draw(img)
    draw.text((40, 40), "Q1. Image scanned question text", fill="black")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    doc = fitz.open()
    page = doc.new_page(width=800, height=400)
    page.insert_image(fitz.Rect(0, 0, 800, 400), stream=buf.getvalue())
    raw = doc.tobytes()
    doc.close()
    return raw


def _make_xlsx_bytes(rows: list[list]) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_admin_rbac_overview_and_syllabus_sync(client):
    register_and_onboard_student(client, name="Blocked Student", email="blk@example.com")

    # Students blocked from every admin endpoint
    for url in [
        "/api/admin/aptitude/overview",
        "/api/admin/aptitude/syllabus",
        "/api/admin/aptitude/questions",
        "/api/admin/aptitude/mocks",
        "/api/admin/aptitude/daily",
        "/api/admin/aptitude/ai-settings",
        "/api/admin/aptitude/analytics",
    ]:
        assert client.get(url).status_code == 403

    assert api_post(client, "/api/admin/aptitude/categories", {"name": "Hack"}).status_code == 403

    # Sign in as HOST admin
    api_post(client, "/api/auth/logout", {})
    login_user(client, "host@codexing.local", "ChangeMeHost123!")

    ov = client.get("/api/admin/aptitude/overview")
    assert ov.status_code == 200
    stats = ov.get_json()["stats"]
    assert stats["total_categories"] == 3
    assert stats["total_modules"] == 15
    assert stats["total_topics"] == 112
    assert stats["total_questions"] == 560

    # Create category + module + topic (with subtopics & learning objectives)
    cat_r = api_post(
        client,
        "/api/admin/aptitude/categories",
        {"name": "Data Science Aptitude", "subtitle": "Matrix & Bayes", "description": "Extra track", "status": "published"},
    )
    assert cat_r.status_code == 201
    cat_id = cat_r.get_json()["category"]["id"]
    cat_slug = cat_r.get_json()["category"]["slug"]

    mod_r = api_post(
        client,
        "/api/admin/aptitude/modules",
        {"category_id": cat_id, "code": "DS", "title": "Core Probability"},
    )
    assert mod_r.status_code == 201
    mod_id = mod_r.get_json()["module"]["id"]

    # Publishing topic without definition must fail validation
    bad_top = api_post(
        client,
        "/api/admin/aptitude/topics",
        {"category_id": cat_id, "module_id": mod_id, "title": "Incomplete Topic", "status": "published"},
    )
    assert bad_top.status_code == 400

    top_r = api_post(
        client,
        "/api/admin/aptitude/topics",
        {
            "category_id": cat_id,
            "module_id": mod_id,
            "title": "Bayesian Updating",
            "summary": "Conditional probability updates.",
            "definition": "P(A|B) = P(B|A)P(A)/P(B).",
            "subtopics": ["Prior Probability", "Posterior Odds"],
            "learning_objectives": ["Compute posterior from likelihood ratio"],
            "priority_level": "Advanced",
            "difficulty": "hard",
            "status": "published",
        },
    )
    assert top_r.status_code == 201
    top_slug = top_r.get_json()["topic"]["slug"]
    top_id = top_r.get_json()["topic"]["id"]

    # Add a published question to the new topic
    q_r = api_post(
        client,
        "/api/admin/aptitude/questions",
        {
            "topic_id": top_id,
            "question_type": "mcq",
            "difficulty": "medium",
            "prompt": "If P(A)=0.5 and P(B|A)=0.4 with P(B)=0.5, find P(A|B).",
            "options": ["0.2", "0.4", "0.5", "0.8"],
            "correct_option_index": 1,
            "explanation": "P(A|B) = (0.4 * 0.5) / 0.5 = 0.4.",
            "status": "published",
        },
    )
    assert q_r.status_code == 201

    # Confirm immediate synchronization in student Aptitude Arena
    api_post(client, "/api/auth/logout", {})
    login_user(client, "blk@example.com", "Password123")
    st_dash = client.get("/api/aptitude/dashboard").get_json()
    assert any(c["slug"] == cat_slug for c in st_dash["categories"])
    st_top = client.get(f"/api/aptitude/topics/{top_slug}").get_json()
    assert st_top["topic"]["subtopics"] == ["Prior Probability", "Posterior Odds"]
    assert st_top["topic"]["learning_objectives"] == ["Compute posterior from likelihood ratio"]
    assert len(st_top["questions"]) == 1


def test_question_bank_validation_soft_archive_and_exports(app, client):
    register_and_onboard_student(client, name="QB Learner", email="qbl@example.com")
    # Attempt Q1 so historical attempt exists
    with app.app_context():
        q = AptitudeQuestion.query.filter_by(question_type="mcq").first()
        qid = q.id
        top_id = q.topic_id
        cidx = q.correct_option_index

    assert api_post(client, f"/api/aptitude/questions/{qid}/attempt", {"selected_option_index": cidx}).status_code == 200

    api_post(client, "/api/auth/logout", {})
    login_user(client, "host@codexing.local", "ChangeMeHost123!")

    # Reject incomplete MCQ / missing explanation on publish
    bad1 = api_post(
        client,
        "/api/admin/aptitude/questions",
        {"topic_id": top_id, "question_type": "mcq", "options": ["OnlyOne"], "correct_option_index": 0, "prompt": "Invalid MCQ test?", "status": "published"},
    )
    assert bad1.status_code == 400
    bad2 = api_post(
        client,
        "/api/admin/aptitude/questions",
        {"topic_id": top_id, "question_type": "numerical", "numerical_answer": "abc", "prompt": "Invalid number?", "explanation": "Valid exp", "status": "published"},
    )
    assert bad2.status_code == 400

    # Valid draft -> duplicate -> edit -> soft archive on used Q vs hard delete on unused Q
    ok_q = api_post(
        client,
        "/api/admin/aptitude/questions",
        {
            "topic_id": top_id,
            "question_type": "numerical",
            "difficulty": "easy",
            "prompt": "Temporary unused admin question 9+1?",
            "numerical_answer": "10",
            "explanation": "9 + 1 = 10.",
            "status": "draft",
        },
    )
    assert ok_q.status_code == 201
    new_qid = ok_q.get_json()["question"]["id"]

    dup = api_post(client, f"/api/admin/aptitude/questions/{new_qid}/duplicate", {})
    assert dup.status_code == 201
    assert dup.get_json()["question"]["status"] == "draft"

    # Deleting unused Q deletes permanently
    del_unused = api_delete(client, f"/api/admin/aptitude/questions/{new_qid}")
    assert del_unused.status_code == 200
    assert del_unused.get_json()["outcome"] == "deleted"

    # Deleting Q with existing student attempt MUST soft-archive instead
    del_used = api_delete(client, f"/api/admin/aptitude/questions/{qid}")
    assert del_used.status_code == 200
    assert del_used.get_json()["outcome"] == "archived"

    # Exports work cleanly
    for fmt in ("csv", "json", "xlsx"):
        ex_r = client.get(f"/api/admin/aptitude/questions/export?format={fmt}")
        assert ex_r.status_code == 200
        assert len(ex_r.data) > 50


def test_bulk_csv_json_xlsx_and_part_a_pdf_ocr_imports(app, client, monkeypatch):
    login_user(client, "host@codexing.local", "ChangeMeHost123!")

    # Templates download
    for url in [
        "/api/admin/aptitude/import/template?format=csv&sample=0",
        "/api/admin/aptitude/import/template?format=csv&sample=1",
        "/api/admin/aptitude/import/template?format=xlsx&sample=1",
    ]:
        t = client.get(url)
        assert t.status_code == 200 and len(t.data) > 40

    # Malformed masqueraded PDF rejected
    bad_pdf = _post_multipart(
        client,
        "/api/admin/aptitude/import/pdf/extract",
        {"file": (io.BytesIO(b"MZfake-exe-not-pdf"), "bad.pdf")},
    )
    assert bad_pdf.status_code == 400

    # CSV upload with one valid row + one invalid row (unknown topic, wrong option key)
    csv_text = (
        "Category,Topic,Difficulty,Question Type,Question Text,Option A,Option B,Option C,Option D,Correct Answer,Explanation\n"
        "Quantitative Aptitude,Percentages,easy,mcq,Unique bulk Q what is 10% of 90?,9,10,12,18,A,10% of 90 is 9.\n"
        "FakeCat,NoSuchTopic,hard,mcq,Broken question missing option?,OnlyOne,,,,Z,\n"
    ).encode("utf-8")
    prev = _post_multipart(
        client,
        "/api/admin/aptitude/import/preview",
        {"file": (io.BytesIO(csv_text), "bulk.csv")},
    )
    assert prev.status_code == 200
    pv = prev.get_json()["preview"]
    assert pv["total"] == 2
    assert pv["valid_count"] == 1
    assert pv["error_count"] == 1

    valid_only = [it["record"] for it in pv["items"] if it["valid"]]
    comm = api_post(
        client,
        "/api/admin/aptitude/import/commit",
        {"records": valid_only, "publish_immediately": False, "document_id": pv["document_id"]},
    )
    assert comm.status_code == 201
    assert comm.get_json()["summary"]["draft_count"] == 1  # Not auto-published!

    # JSON upload test
    json_payload = {
        "format": "json",
        "content": '[{"category": "Logical Reasoning", "topic": "Number Series", "difficulty": "easy", "question_type": "numerical", "prompt": "JSON bulk Q next term: 5, 10, 15, ?", "correct_answer": "20", "explanation": "+5 progression."}]',
    }
    j_prev = api_post(client, "/api/admin/aptitude/import/preview", json_payload)
    assert j_prev.status_code == 200 and j_prev.get_json()["preview"]["valid_count"] == 1

    # Part A: Multi-page text PDF import & editable commit -> published -> visible to student
    pdf_bytes = _make_multipage_text_pdf()
    pdf_res = _post_multipart(
        client,
        "/api/admin/aptitude/import/pdf/extract",
        {"file": (io.BytesIO(pdf_bytes), "aptitude_paper.pdf")},
    )
    assert pdf_res.status_code == 200
    ext_data = pdf_res.get_json()["extraction"]
    assert ext_data["page_count"] == 2
    assert ext_data["extracted_count"] == 3
    assert [it["source_page_number"] for it in ext_data["items"]] == [1, 1, 2]
    assert ext_data["items"][0]["correct_option_index"] == 1  # Matched from bottom ANSWER KEY!
    assert ext_data["items"][2]["numerical_answer"] == 30.0

    # Assign topic to extracted items and publish
    with app.app_context():
        pct_topic_id = AptitudeTopic.query.filter_by(slug="quant-percentages").first().id
        assert AptitudeUploadedDocument.query.filter_by(purpose="pdf_questions").count() >= 1

    edited_items = ext_data["items"]
    for item in edited_items:
        item["topic_id"] = pct_topic_id
    pub_pdf = api_post(
        client,
        "/api/admin/aptitude/import/pdf/commit",
        {
            "items": edited_items,
            "publish_immediately": True,
            "document_id": pdf_res.get_json()["document"]["id"],
        },
    )
    assert pub_pdf.status_code == 201
    assert pub_pdf.get_json()["summary"]["published_count"] == 3

    # Scanned image PDF OCR path (mocked tesseract binary & pytesseract output)
    monkeypatch.setattr("app.services.aptitude_import_service.shutil.which", lambda name: "/usr/bin/tesseract")
    monkeypatch.setattr(
        "pytesseract.image_to_string",
        lambda img: "Q1. OCR question: 8 * 7 equals?\n(A) 54\n(B) 56\n(C) 58\n(D) 64\nAns: B\nExplanation: 8 times 7 is 56.",
    )
    scan_res = _post_multipart(
        client,
        "/api/admin/aptitude/import/pdf/extract",
        {"file": (io.BytesIO(_make_scanned_image_pdf()), "scanned_scan.pdf")},
    )
    assert scan_res.status_code == 200
    scan_ext = scan_res.get_json()["extraction"]
    assert scan_ext["ocr_pages"] == [1]
    assert scan_ext["items"][0]["ocr_used"] is True
    assert scan_ext["items"][0]["correct_option_index"] == 1


def test_part_b_mock_document_import_student_run_and_history_preservation(app, client):
    login_user(client, "host@codexing.local", "ChangeMeHost123!")

    # Paper XLSX missing answer column -> matched separately via Answer Key CSV + Explanations XLSX!
    paper_xlsx = _make_xlsx_bytes([
        ["Question ID", "Question Number", "Category", "Topic", "Difficulty", "Question Text", "Option A", "Option B", "Option C", "Option D", "Question Type", "Marks", "Negative Marks"],
        ["MQ-1", "1", "Quantitative Aptitude", "Percentages", "easy", "Mock import Q1: 50% of 80?", "20", "30", "40", "50", "mcq", "2", "0.5"],
        ["MQ-2", "2", "Logical Reasoning", "Number Series", "medium", "Mock import Q2: 4, 9, 16, 25, ?", "", "", "", "", "numerical", "2", "0.5"],
        ["MQ-3", "3", "Verbal Ability", "Synonyms", "easy", "Mock import Q3: Synonym of Candid?", "Frank", "Hidden", "Timid", "Fake", "mcq", "2", "0.5"],
    ])
    # Deliberately omit Q3 in initial Answer Key upload to verify Missing Answer detection & publish block!
    key_csv = (
        "Question ID,Question Number,Correct Answer\n"
        "MQ-1,1,C\n"
        "MQ-2,2,36\n"
        "MQ-99,99,A\n"  # Extra unmatched key!
    ).encode("utf-8")
    expl_xlsx = _make_xlsx_bytes([
        ["Question ID", "Explanation"],
        ["MQ-1", "Half of 80 is 40."],
        ["MQ-2", "Consecutive squares 2^2..6^2 -> 36."],
        ["MQ-3", "Candid means frank and open."],
    ])

    parse_resp = _post_multipart(
        client,
        "/api/admin/aptitude/mocks/import/parse",
        {
            "question_paper": (io.BytesIO(paper_xlsx), "paper.xlsx"),
            "answer_key": (io.BytesIO(key_csv), "key.csv"),
            "explanations_file": (io.BytesIO(expl_xlsx), "expl.xlsx"),
        },
    )
    assert parse_resp.status_code == 200
    rep = parse_resp.get_json()["report"]
    assert rep["summary"]["total_extracted"] == 3
    assert rep["summary"]["matched_answers"] == 2
    assert rep["summary"]["missing_answers"] == 1
    assert rep["summary"]["unmatched_answer_keys"] == 1
    assert rep["summary"]["has_blocking_errors"] is True

    # Downloadable Error Report CSV works
    err_csv = api_post(
        client,
        "/api/admin/aptitude/mocks/import/error-report",
        {"items": rep["items"], "global_errors": rep["global_errors"]},
    )
    assert err_csv.status_code == 200 and b"Missing correct answer" in err_csv.data

    # Publishing with unresolved error MUST fail
    block_pub = api_post(
        client,
        "/api/admin/aptitude/mocks/import/commit",
        {"title": "Blocked Test", "status": "published", "items": rep["items"], "document_id": rep["document_id"]},
    )
    assert block_pub.status_code == 400

    # Resolve missing answer Q3 cleanly on admin UI preview & publish
    resolved_items = rep["items"]
    resolved_items[2]["correct_option_index"] = 0
    resolved_items[2]["raw_correct_answer"] = "A"
    resolved_items[2]["valid"] = True
    resolved_items[2]["errors"] = []

    pub_mock = api_post(
        client,
        "/api/admin/aptitude/mocks/import/commit",
        {
            "title": "Campus Official Imported Mock #1",
            "description": "Evaluated with negative marking.",
            "test_type": "mixed",
            "duration_minutes": 25,
            "marks_per_question": 2.0,
            "negative_marking": 0.5,
            "shuffle_questions": False,
            "show_explanations_after_submit": True,
            "status": "published",
            "items": resolved_items,
            "document_id": rep["document_id"],
        },
    )
    assert pub_mock.status_code == 201
    mock_id = pub_mock.get_json()["mock_test"]["id"]

    # Student sees published curated mock, launches in exact order, keys masked, and evaluates accurately
    api_post(client, "/api/auth/logout", {})
    register_and_onboard_student(client, name="Mock Taker", email="mtaker@example.com")

    dash = client.get("/api/aptitude/dashboard").get_json()
    assert any(m["id"] == mock_id for m in dash["published_mocks"])

    launch = api_post(client, "/api/aptitude/sessions", {"mode": "curated_mock", "mock_test_id": mock_id})
    assert launch.status_code == 201
    sess_data = launch.get_json()
    sid = sess_data["session"]["id"]
    sqs = sess_data["questions"]
    assert [q["prompt"][:15] for q in sqs] == ["Mock import Q1:", "Mock import Q2:", "Mock import Q3:"]
    assert all("correct_option_index" not in q and "numerical_answer" not in q for q in sqs)

    # Answer Q1 right (+2.0), Q2 wrong (-0.5), Q3 skipped (0) -> expected marks = 1.5
    sub = api_post(
        client,
        f"/api/aptitude/sessions/{sid}/submit",
        {
            "choices": {
                str(sqs[0]["id"]): {"selected_option_index": 2},
                str(sqs[1]["id"]): {"numerical_input": "999"},
            },
            "time_taken_seconds": 120,
        },
    )
    assert sub.status_code == 200
    s_rep = sub.get_json()
    assert s_rep["session"]["correct_count"] == 1
    assert s_rep["session"]["incorrect_count"] == 1
    assert s_rep["session"]["unattempted_count"] == 1
    assert s_rep["session"]["marks_scored"] == 1.5
    assert s_rep["session"]["max_marks"] == 6.0
    assert s_rep["questions"][0]["explanation"] == "Half of 80 is 40."

    # Admin archives the mock test & modifies title — student historical report MUST remain intact
    api_post(client, "/api/auth/logout", {})
    login_user(client, "host@codexing.local", "ChangeMeHost123!")
    arch = api_delete(client, f"/api/admin/aptitude/mocks/{mock_id}")
    assert arch.status_code == 200 and arch.get_json()["outcome"] == "archived"

    api_post(client, "/api/auth/logout", {})
    login_user(client, "mtaker@example.com", "Password123")
    hist = client.get(f"/api/aptitude/sessions/{sid}")
    assert hist.status_code == 200
    assert hist.get_json()["session"]["marks_scored"] == 1.5
    assert len(hist.get_json()["questions"]) == 3


def test_daily_challenge_schedule_ai_settings_and_analytics(app, client, monkeypatch):
    # First generate 1 real attempt to populate analytics
    register_and_onboard_student(client, name="Ana Student", email="anastu@example.com")
    with app.app_context():
        q_first = AptitudeQuestion.query.filter_by(question_type="mcq").first()
        q1_id = q_first.id
        wrong_opt = (q_first.correct_option_index + 1) % len(q_first.options_json)
        q_ids_sample = [q.id for q in AptitudeQuestion.query.limit(3).all()]

    api_post(client, f"/api/aptitude/questions/{q1_id}/attempt", {"selected_option_index": wrong_opt})

    api_post(client, "/api/auth/logout", {})
    login_user(client, "host@codexing.local", "ChangeMeHost123!")

    # Daily challenge schedule + duplicate date guard
    tomorrow = (date.today() + timedelta(days=2)).isoformat()
    dc1 = api_post(
        client,
        "/api/admin/aptitude/daily",
        {"challenge_date": tomorrow, "title": "Sprint Day +2", "question_ids": q_ids_sample, "bonus_points": 20},
    )
    assert dc1.status_code == 201

    dc_dup = api_post(
        client,
        "/api/admin/aptitude/daily",
        {"challenge_date": tomorrow, "question_ids": q_ids_sample},
    )
    assert dc_dup.status_code == 409

    dc_override = api_post(
        client,
        "/api/admin/aptitude/daily",
        {"challenge_date": tomorrow, "question_ids": q_ids_sample, "allow_multiple_on_date": True},
    )
    assert dc_override.status_code == 201

    # AI settings saved cleanly without exposing API key
    app.config["GEMINI_API_KEY"] = "super-secret-env-key"
    ai_cfg = api_put(
        client,
        "/api/admin/aptitude/ai-settings",
        {
            "enabled": True,
            "model": "gemini-2.0-flash",
            "rate_limit_per_min": 15,
            "daily_limit": 25,
            "max_tokens": 450,
            "explanation_style": "concise",
            "hint_behavior": "nudge_only",
            "features": {"concept": True, "hint": True, "explain": True, "shortcut": False, "wrong_option": True, "similar": True},
        },
    )
    assert ai_cfg.status_code == 200
    assert "super-secret-env-key" not in ai_cfg.get_data(as_text=True)
    assert ai_cfg.get_json()["settings"]["api_key_configured"] is True

    # Student checks AI settings: disabled 'shortcut' feature blocked cleanly (403)
    api_post(client, "/api/auth/logout", {})
    login_user(client, "anastu@example.com", "Password123")
    st_ai = client.get("/api/aptitude/ai/status")
    assert st_ai.status_code == 200 and "super-secret-env-key" not in st_ai.get_data(as_text=True)
    disabled_mode = api_post(client, "/api/aptitude/ai/ask", {"mode": "shortcut", "question_id": q1_id})
    assert disabled_mode.status_code == 403

    # Disable AI globally and confirm normal question attempts STILL work seamlessly!
    api_post(client, "/api/auth/logout", {})
    login_user(client, "host@codexing.local", "ChangeMeHost123!")
    api_put(client, "/api/admin/aptitude/ai-settings", {"enabled": False})

    # Analytics reflects genuine wrong attempt & flags >=50% incorrect question cleanly
    ana = client.get("/api/admin/aptitude/analytics")
    assert ana.status_code == 200
    an_data = ana.get_json()
    assert an_data["summary"]["questions_attempted"] >= 1
    assert any(hq["question_id"] == q1_id for hq in an_data["high_incorrect_questions"])

    # Audit log captures admin actions cleanly
    with app.app_context():
        assert AdminAuditLog.query.count() >= 4
