"""Admin REST API endpoints for Codexing Aptitude Management & Document Import."""

import csv
import io
from pathlib import Path

from flask import Blueprint, Response, g, jsonify, request

from app.auth.security import require_roles
from app.extensions import db
from app.models.aptitude import (
    AdminAuditLog,
    AptitudeCategory,
    AptitudeDailyChallenge,
    AptitudeMockTest,
    AptitudeModule,
    AptitudeQuestion,
    AptitudeSession,
    AptitudeTopic,
)
from app.services.aptitude_admin_service import (
    archive_or_delete_question,
    archive_or_delete_topic,
    commit_imported_mock_bundle,
    commit_imported_questions,
    duplicate_admin_question,
    get_admin_aptitude_analytics,
    get_admin_aptitude_overview,
    get_admin_syllabus_tree,
    get_ai_settings,
    list_admin_daily_challenges,
    list_admin_questions,
    log_admin_action,
    remove_ai_configuration,
    reorder_topics_order,
    save_ai_settings,
    save_category,
    save_daily_challenge,
    save_mock_test,
    save_module,
    save_topic,
    test_ai_connection,
    save_admin_question,
)
from app.services.aptitude_import_service import (
    build_spreadsheet_template,
    export_questions_bundle,
    extract_questions_from_pdf,
    get_ocr_capabilities,
    parse_json_questions,
    parse_mock_document_bundle,
    parse_spreadsheet_bytes,
    save_uploaded_document,
    validate_import_batch,
)


aptitude_admin_api = Blueprint("aptitude_admin_api", __name__, url_prefix="/api/admin/aptitude")


# ---------------------------------------------------------------------------
# 1. Overview & Audit Log
# ---------------------------------------------------------------------------
@aptitude_admin_api.get("/overview")
@require_roles("HOST", "ADMIN")
def overview():
    return jsonify(get_admin_aptitude_overview())


@aptitude_admin_api.get("/audit-logs")
@require_roles("HOST", "ADMIN")
def audit_logs():
    rows = AdminAuditLog.query.order_by(AdminAuditLog.created_at.desc()).limit(50).all()
    return jsonify({"logs": [r.to_dict() for r in rows]})


# ---------------------------------------------------------------------------
# 2. Syllabus Management (Categories, Modules, Topics & Ordering)
# ---------------------------------------------------------------------------
@aptitude_admin_api.get("/syllabus")
@require_roles("HOST", "ADMIN")
def syllabus_tree():
    return jsonify(get_admin_syllabus_tree())


@aptitude_admin_api.post("/categories")
@require_roles("HOST", "ADMIN")
def create_category():
    data = request.get_json(silent=True) or {}
    cat, err = save_category(data, g.current_user)
    if err:
        return jsonify({"error": err}), 400
    return jsonify({"category": cat.to_dict()}), 201


@aptitude_admin_api.put("/categories/<int:cat_id>")
@require_roles("HOST", "ADMIN")
def update_category(cat_id: int):
    cat = db.session.get(AptitudeCategory, cat_id)
    if not cat:
        return jsonify({"error": "Category not found."}), 404
    data = request.get_json(silent=True) or {}
    cat, err = save_category(data, g.current_user, existing=cat)
    if err:
        return jsonify({"error": err}), 400
    return jsonify({"category": cat.to_dict()})


@aptitude_admin_api.patch("/categories/<int:cat_id>/status")
@require_roles("HOST", "ADMIN")
def update_category_status(cat_id: int):
    cat = db.session.get(AptitudeCategory, cat_id)
    if not cat:
        return jsonify({"error": "Category not found."}), 404
    data = request.get_json(silent=True) or {}
    status = (data.get("status") or "").strip().lower()
    if status not in ("draft", "published", "archived"):
        return jsonify({"error": "Status must be draft, published, or archived."}), 400
    cat.status = status
    log_admin_action(g.current_user, f"aptitude.category.{status}", "category", cat.id, f"Set category '{cat.name}' status to {status}")
    db.session.commit()
    return jsonify({"category": cat.to_dict()})


@aptitude_admin_api.post("/modules")
@require_roles("HOST", "ADMIN")
def create_module():
    data = request.get_json(silent=True) or {}
    mod, err = save_module(data, g.current_user)
    if err:
        return jsonify({"error": err}), 400
    return jsonify({"module": mod.to_dict()}), 201


@aptitude_admin_api.put("/modules/<int:mod_id>")
@require_roles("HOST", "ADMIN")
def update_module(mod_id: int):
    mod = db.session.get(AptitudeModule, mod_id)
    if not mod:
        return jsonify({"error": "Module not found."}), 404
    data = request.get_json(silent=True) or {}
    mod, err = save_module(data, g.current_user, existing=mod)
    if err:
        return jsonify({"error": err}), 400
    return jsonify({"module": mod.to_dict()})


@aptitude_admin_api.post("/topics")
@require_roles("HOST", "ADMIN")
def create_topic():
    data = request.get_json(silent=True) or {}
    topic, err = save_topic(data, g.current_user)
    if err:
        return jsonify({"error": err}), 400
    return jsonify({"topic": topic.to_dict(include_content=True)}), 201


@aptitude_admin_api.put("/topics/<int:topic_id>")
@require_roles("HOST", "ADMIN")
def update_topic(topic_id: int):
    topic = db.session.get(AptitudeTopic, topic_id)
    if not topic:
        return jsonify({"error": "Topic not found."}), 404
    data = request.get_json(silent=True) or {}
    topic, err = save_topic(data, g.current_user, existing=topic)
    if err:
        return jsonify({"error": err}), 400
    return jsonify({"topic": topic.to_dict(include_content=True)})


@aptitude_admin_api.patch("/topics/<int:topic_id>/status")
@require_roles("HOST", "ADMIN")
def update_topic_status(topic_id: int):
    topic = db.session.get(AptitudeTopic, topic_id)
    if not topic:
        return jsonify({"error": "Topic not found."}), 404
    data = request.get_json(silent=True) or {}
    status = (data.get("status") or "").strip().lower()
    updated, err = save_topic({"title": topic.title, "status": status}, g.current_user, existing=topic)
    if err:
        return jsonify({"error": err}), 400
    return jsonify({"topic": updated.to_dict(include_content=True)})


@aptitude_admin_api.post("/topics/reorder")
@require_roles("HOST", "ADMIN")
def reorder_topics():
    data = request.get_json(silent=True) or {}
    ok, err = reorder_topics_order(data.get("topic_ids") or [], g.current_user)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"message": "Topic ordering saved."})


@aptitude_admin_api.delete("/topics/<int:topic_id>")
@require_roles("HOST", "ADMIN")
def delete_or_archive_topic_route(topic_id: int):
    topic = db.session.get(AptitudeTopic, topic_id)
    if not topic:
        return jsonify({"error": "Topic not found."}), 404
    outcome, msg = archive_or_delete_topic(topic, g.current_user)
    return jsonify({"outcome": outcome, "message": msg})


# ---------------------------------------------------------------------------
# 3. Question Bank Management & Export
# ---------------------------------------------------------------------------
@aptitude_admin_api.get("/questions")
@require_roles("HOST", "ADMIN")
def list_questions():
    filters = {
        "search": request.args.get("search") or "",
        "category_id": request.args.get("category_id") or "",
        "module_id": request.args.get("module_id") or "",
        "topic_id": request.args.get("topic_id") or "",
        "difficulty": request.args.get("difficulty") or "",
        "question_type": request.args.get("question_type") or "",
        "status": request.args.get("status") or "",
    }
    page = int(request.args.get("page") or 1)
    per_page = int(request.args.get("per_page") or 20)
    return jsonify(list_admin_questions(filters, page=page, per_page=per_page))


@aptitude_admin_api.post("/questions")
@require_roles("HOST", "ADMIN")
def create_question():
    data = request.get_json(silent=True) or {}
    q, err = save_admin_question(data, g.current_user)
    if err:
        return jsonify({"error": err}), 400
    return jsonify({"question": q.to_dict(include_solution=True)}), 201


@aptitude_admin_api.put("/questions/<int:q_id>")
@require_roles("HOST", "ADMIN")
def update_question(q_id: int):
    q = db.session.get(AptitudeQuestion, q_id)
    if not q:
        return jsonify({"error": "Question not found."}), 404
    data = request.get_json(silent=True) or {}
    q, err = save_admin_question(data, g.current_user, existing=q)
    if err:
        return jsonify({"error": err}), 400
    return jsonify({"question": q.to_dict(include_solution=True)})


@aptitude_admin_api.patch("/questions/<int:q_id>/status")
@require_roles("HOST", "ADMIN")
def update_question_status(q_id: int):
    q = db.session.get(AptitudeQuestion, q_id)
    if not q:
        return jsonify({"error": "Question not found."}), 404
    data = request.get_json(silent=True) or {}
    status = (data.get("status") or "").strip().lower()
    updated, err = save_admin_question({"status": status}, g.current_user, existing=q)
    if err:
        return jsonify({"error": err}), 400
    return jsonify({"question": updated.to_dict(include_solution=True)})


@aptitude_admin_api.post("/questions/<int:q_id>/duplicate")
@require_roles("HOST", "ADMIN")
def duplicate_question(q_id: int):
    q = db.session.get(AptitudeQuestion, q_id)
    if not q:
        return jsonify({"error": "Question not found."}), 404
    copy_q = duplicate_admin_question(q, g.current_user)
    return jsonify({"question": copy_q.to_dict(include_solution=True)}), 201


@aptitude_admin_api.delete("/questions/<int:q_id>")
@require_roles("HOST", "ADMIN")
def delete_question(q_id: int):
    q = db.session.get(AptitudeQuestion, q_id)
    if not q:
        return jsonify({"error": "Question not found."}), 404
    outcome, msg = archive_or_delete_question(q, g.current_user)
    return jsonify({"outcome": outcome, "message": msg})


@aptitude_admin_api.get("/questions/export")
@require_roles("HOST", "ADMIN")
def export_questions():
    fmt = (request.args.get("format") or "csv").strip().lower()
    if fmt not in ("csv", "json", "xlsx"):
        return jsonify({"error": "Supported export formats are csv, json, and xlsx."}), 400
    filters = {
        "search": request.args.get("search") or "",
        "category_id": request.args.get("category_id") or "",
        "module_id": request.args.get("module_id") or "",
        "topic_id": request.args.get("topic_id") or "",
        "difficulty": request.args.get("difficulty") or "",
        "question_type": request.args.get("question_type") or "",
        "status": request.args.get("status") or "",
    }
    res = list_admin_questions(filters, page=1, per_page=2000)
    ids = [q["id"] for q in res["questions"]]
    rows = AptitudeQuestion.query.filter(AptitudeQuestion.id.in_(ids or [-1])).order_by(AptitudeQuestion.id).all()
    raw_bytes, mimetype, filename = export_questions_bundle(rows, fmt=fmt)
    return Response(
        raw_bytes,
        mimetype=mimetype,
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ---------------------------------------------------------------------------
# 4. Bulk Upload (CSV, JSON, XLSX) & PDF/OCR Import (Part A)
# ---------------------------------------------------------------------------
@aptitude_admin_api.get("/import/template")
@require_roles("HOST", "ADMIN")
def download_import_template():
    fmt = (request.args.get("format") or "csv").strip().lower()
    sample = (request.args.get("sample") or "0").strip().lower() in ("1", "true", "yes")
    if fmt not in ("csv", "xlsx"):
        return jsonify({"error": "Template format must be csv or xlsx."}), 400
    raw_bytes, mimetype, filename = build_spreadsheet_template(fmt=fmt, sample=sample)
    return Response(
        raw_bytes,
        mimetype=mimetype,
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@aptitude_admin_api.post("/import/preview")
@require_roles("HOST", "ADMIN")
def bulk_import_preview():
    publish_default = False
    doc_id = None
    parse_errors: list[str] = []

    if request.files.get("file"):
        f = request.files["file"]
        publish_default = str(request.form.get("publish_immediately", "false")).lower() == "true"
        doc, raw_bytes, err = save_uploaded_document(
            g.current_user.id, f, "bulk_questions", (".csv", ".json", ".xlsx")
        )
        if err:
            return jsonify({"error": err}), 400
        doc_id = doc.id
        ext = Path(doc.original_filename).suffix.lower()
        if ext == ".json":
            raw_items, parse_errors = parse_json_questions(raw_bytes)
        else:
            raw_items, parse_errors = parse_spreadsheet_bytes(raw_bytes, ext)
        doc.extraction_status = "completed" if not parse_errors else "failed"
        db.session.commit()
    else:
        data = request.get_json(silent=True) or {}
        fmt = (data.get("format") or "csv").strip().lower()
        content = data.get("content") or ""
        publish_default = bool(data.get("publish_immediately", False))
        if not content:
            return jsonify({"error": "Upload a file or provide raw CSV/JSON content."}), 400
        if fmt == "json":
            raw_items, parse_errors = parse_json_questions(content)
        else:
            raw_items, parse_errors = parse_spreadsheet_bytes(content.encode("utf-8"), ".csv")

    if parse_errors and not raw_items:
        return jsonify({"error": parse_errors[0], "errors": parse_errors}), 400

    preview = validate_import_batch(raw_items, default_publish=publish_default)
    preview["parse_warnings"] = parse_errors
    preview["document_id"] = doc_id
    return jsonify({"preview": preview})


@aptitude_admin_api.post("/import/commit")
@require_roles("HOST", "ADMIN")
def bulk_import_commit():
    data = request.get_json(silent=True) or {}
    records = data.get("records") or data.get("items") or []
    if not records:
        return jsonify({"error": "No records supplied for import."}), 400
    publish_now = bool(data.get("publish_immediately", False))
    skip_dups = bool(data.get("skip_duplicates", True))
    doc_id = data.get("document_id")
    summary = commit_imported_questions(
        records,
        g.current_user,
        publish_immediately=publish_now,
        skip_duplicates=skip_dups,
        source_document_id=doc_id,
    )
    return jsonify({"summary": summary}), 201


@aptitude_admin_api.get("/import/ocr-status")
@require_roles("HOST", "ADMIN")
def ocr_status():
    return jsonify(get_ocr_capabilities())


@aptitude_admin_api.post("/import/pdf/extract")
@require_roles("HOST", "ADMIN")
def extract_pdf_questions_route():
    file_obj = request.files.get("file")
    doc, raw_bytes, err = save_uploaded_document(
        g.current_user.id, file_obj, "pdf_questions", (".pdf",)
    )
    if err:
        return jsonify({"error": err}), 400

    try:
        res = extract_questions_from_pdf(raw_bytes, doc_id=doc.id)
    except Exception as exc:
        doc.extraction_status = "failed"
        doc.extraction_summary_json = {"error": str(exc)}
        db.session.commit()
        return jsonify({"error": f"Unable to parse PDF cleanly: {exc}"}), 400

    doc.page_count = int(res.get("page_count") or 1)
    doc.extraction_status = "partial_ocr" if res.get("ocr_pages") else "completed"
    doc.extraction_summary_json = {
        "extracted_count": res["extracted_count"],
        "ocr_pages": res.get("ocr_pages") or [],
    }
    log_admin_action(
        g.current_user,
        "aptitude.pdf.extract",
        "uploaded_document",
        doc.id,
        f"Extracted {res['extracted_count']} candidate questions from PDF '{doc.original_filename}' ({doc.page_count} pages)",
    )
    db.session.commit()
    return jsonify({"document": doc.to_dict(), "extraction": res})


@aptitude_admin_api.post("/import/pdf/commit")
@require_roles("HOST", "ADMIN")
def commit_pdf_questions_route():
    data = request.get_json(silent=True) or {}
    items = data.get("items") or []
    if not items:
        return jsonify({"error": "No extracted questions provided."}), 400
    publish_now = bool(data.get("publish_immediately", False))
    skip_dups = bool(data.get("skip_duplicates", True))
    doc_id = data.get("document_id")
    summary = commit_imported_questions(
        items,
        g.current_user,
        publish_immediately=publish_now,
        skip_duplicates=skip_dups,
        source_document_id=doc_id,
        action_label="aptitude.pdf.commit",
    )
    return jsonify({"summary": summary}), 201


# ---------------------------------------------------------------------------
# 5. Mock Test Manager & Document Import (Part B)
# ---------------------------------------------------------------------------
@aptitude_admin_api.get("/mocks")
@require_roles("HOST", "ADMIN")
def list_mocks():
    rows = AptitudeMockTest.query.order_by(AptitudeMockTest.created_at.desc()).all()
    out = []
    for m in rows:
        d = m.to_dict()
        d["attempts_count"] = AptitudeSession.query.filter_by(mock_test_id=m.id, status="submitted").count()
        out.append(d)
    return jsonify({"mocks": out})


@aptitude_admin_api.get("/mocks/<int:mock_id>")
@require_roles("HOST", "ADMIN")
def get_mock_detail(mock_id: int):
    mock = db.session.get(AptitudeMockTest, mock_id)
    if not mock:
        return jsonify({"error": "Mock test not found."}), 404
    d = mock.to_dict()
    d["questions_snapshot"] = mock.question_snapshot_json or []
    return jsonify({"mock": d})


@aptitude_admin_api.post("/mocks")
@require_roles("HOST", "ADMIN")
def create_mock():
    data = request.get_json(silent=True) or {}
    mock, err = save_mock_test(data, g.current_user)
    if err:
        return jsonify({"error": err}), 400
    return jsonify({"mock": mock.to_dict()}), 201


@aptitude_admin_api.put("/mocks/<int:mock_id>")
@require_roles("HOST", "ADMIN")
def update_mock(mock_id: int):
    mock = db.session.get(AptitudeMockTest, mock_id)
    if not mock:
        return jsonify({"error": "Mock test not found."}), 404
    data = request.get_json(silent=True) or {}
    mock, err = save_mock_test(data, g.current_user, existing=mock)
    if err:
        return jsonify({"error": err}), 400
    return jsonify({"mock": mock.to_dict()})


@aptitude_admin_api.patch("/mocks/<int:mock_id>/status")
@require_roles("HOST", "ADMIN")
def update_mock_status(mock_id: int):
    mock = db.session.get(AptitudeMockTest, mock_id)
    if not mock:
        return jsonify({"error": "Mock test not found."}), 404
    data = request.get_json(silent=True) or {}
    mock, err = save_mock_test({"title": mock.title, "status": data.get("status")}, g.current_user, existing=mock)
    if err:
        return jsonify({"error": err}), 400
    return jsonify({"mock": mock.to_dict()})


@aptitude_admin_api.delete("/mocks/<int:mock_id>")
@require_roles("HOST", "ADMIN")
def delete_mock(mock_id: int):
    mock = db.session.get(AptitudeMockTest, mock_id)
    if not mock:
        return jsonify({"error": "Mock test not found."}), 404
    used = AptitudeSession.query.filter_by(mock_test_id=mock.id).count()
    if used > 0:
        mock.status = "archived"
        mock.is_available = False
        log_admin_action(g.current_user, "aptitude.mock.archive", "mock_test", mock.id, f"Archived mock '{mock.title}' preserving {used} attempts")
        db.session.commit()
        return jsonify({"outcome": "archived", "message": f"Mock test archived (preserving {used} historical session result(s))."})
    title = mock.title
    db.session.delete(mock)
    log_admin_action(g.current_user, "aptitude.mock.delete", "mock_test", mock_id, f"Deleted unused mock test '{title}'")
    db.session.commit()
    return jsonify({"outcome": "deleted", "message": f"Deleted unused mock test '{title}'."})


@aptitude_admin_api.post("/mocks/import/parse")
@require_roles("HOST", "ADMIN")
def parse_mock_import_route():
    paper_file = request.files.get("question_paper")
    paper_doc, paper_bytes, err = save_uploaded_document(
        g.current_user.id, paper_file, "mock_paper", (".pdf", ".csv", ".xlsx")
    )
    if err:
        return jsonify({"error": err}), 400

    key_bytes, key_ext = None, None
    if request.files.get("answer_key"):
        k_doc, k_bytes, k_err = save_uploaded_document(
            g.current_user.id, request.files["answer_key"], "mock_answer_key", (".csv", ".xlsx")
        )
        if k_err:
            return jsonify({"error": k_err}), 400
        key_bytes = k_bytes
        key_ext = Path(k_doc.original_filename).suffix.lower()

    expl_bytes, expl_ext = None, None
    if request.files.get("explanations_file"):
        e_doc, e_bytes, e_err = save_uploaded_document(
            g.current_user.id, request.files["explanations_file"], "mock_explanations", (".csv", ".xlsx")
        )
        if e_err:
            return jsonify({"error": e_err}), 400
        expl_bytes = e_bytes
        expl_ext = Path(e_doc.original_filename).suffix.lower()

    paper_ext = Path(paper_doc.original_filename).suffix.lower()
    try:
        report = parse_mock_document_bundle(
            paper_bytes,
            paper_ext,
            paper_doc_id=paper_doc.id,
            key_bytes=key_bytes,
            key_ext=key_ext,
            expl_bytes=expl_bytes,
            expl_ext=expl_ext,
        )
    except Exception as exc:
        paper_doc.extraction_status = "failed"
        db.session.commit()
        return jsonify({"error": f"Could not process mock document bundle: {exc}"}), 400

    paper_doc.extraction_status = "completed"
    paper_doc.extraction_summary_json = report["summary"]
    db.session.commit()
    report["document_id"] = paper_doc.id
    return jsonify({"report": report})


@aptitude_admin_api.post("/mocks/import/error-report")
@require_roles("HOST", "ADMIN")
def download_mock_import_errors():
    data = request.get_json(silent=True) or {}
    items = data.get("items") or []
    global_errors = data.get("global_errors") or []

    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Row #", "Question ID", "Question Number", "Status", "Errors", "Warnings", "Prompt"])
    for ge in global_errors:
        writer.writerow(["GLOBAL", "", "", "ERROR", ge, "", ""])
    for it in items:
        if it.get("errors") or it.get("warnings"):
            writer.writerow(
                [
                    it.get("row_number", ""),
                    it.get("question_id", ""),
                    it.get("question_number", ""),
                    "INVALID" if it.get("errors") else "WARNING",
                    "; ".join(it.get("errors") or []),
                    "; ".join(it.get("warnings") or []),
                    (it.get("prompt") or "")[:120],
                ]
            )
    return Response(
        out.getvalue().encode("utf-8"),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=mock_import_error_report.csv"},
    )


@aptitude_admin_api.post("/mocks/import/commit")
@require_roles("HOST", "ADMIN")
def commit_mock_import_route():
    data = request.get_json(silent=True) or {}
    res, err, status_code = commit_imported_mock_bundle(data, g.current_user)
    if err:
        return jsonify({"error": err}), status_code
    return jsonify(res), status_code


# ---------------------------------------------------------------------------
# 6. Daily Challenge Manager
# ---------------------------------------------------------------------------
@aptitude_admin_api.get("/daily")
@require_roles("HOST", "ADMIN")
def list_daily():
    return jsonify({"challenges": list_admin_daily_challenges()})


@aptitude_admin_api.post("/daily")
@require_roles("HOST", "ADMIN")
def create_daily():
    data = request.get_json(silent=True) or {}
    dc, err, status_code = save_daily_challenge(data, g.current_user)
    if err:
        return jsonify({"error": err}), status_code
    return jsonify({"challenge": dc.to_dict()}), status_code


@aptitude_admin_api.put("/daily/<int:daily_id>")
@require_roles("HOST", "ADMIN")
def update_daily(daily_id: int):
    dc = db.session.get(AptitudeDailyChallenge, daily_id)
    if not dc:
        return jsonify({"error": "Daily challenge not found."}), 404
    data = request.get_json(silent=True) or {}
    dc, err, status_code = save_daily_challenge(data, g.current_user, existing=dc)
    if err:
        return jsonify({"error": err}), status_code
    return jsonify({"challenge": dc.to_dict()}), status_code


@aptitude_admin_api.patch("/daily/<int:daily_id>/status")
@require_roles("HOST", "ADMIN")
def update_daily_status(daily_id: int):
    dc = db.session.get(AptitudeDailyChallenge, daily_id)
    if not dc:
        return jsonify({"error": "Daily challenge not found."}), 404
    data = request.get_json(silent=True) or {}
    status = (data.get("status") or "").strip().lower()
    if status not in ("draft", "published", "archived"):
        return jsonify({"error": "Invalid status."}), 400
    dc.status = status
    log_admin_action(g.current_user, f"aptitude.daily.{status}", "daily_challenge", dc.id, f"Set Daily Challenge #{dc.id} to {status}")
    db.session.commit()
    return jsonify({"challenge": dc.to_dict()})


@aptitude_admin_api.get("/daily/<int:daily_id>/preview")
@require_roles("HOST", "ADMIN")
def preview_daily(daily_id: int):
    dc = db.session.get(AptitudeDailyChallenge, daily_id)
    if not dc:
        return jsonify({"error": "Daily challenge not found."}), 404
    qs = AptitudeQuestion.query.filter(AptitudeQuestion.id.in_(dc.question_ids_json or [-1])).all()
    qmap = {q.id: q for q in qs}
    ordered = [qmap[qid].to_dict(include_solution=True) for qid in (dc.question_ids_json or []) if qid in qmap]
    return jsonify({"challenge": dc.to_dict(), "questions": ordered})


# ---------------------------------------------------------------------------
# 7. AI Assistant Settings
# ---------------------------------------------------------------------------
@aptitude_admin_api.get("/ai-settings")
@require_roles("HOST", "ADMIN")
def get_ai_settings_route():
    return jsonify({"settings": get_ai_settings()})


@aptitude_admin_api.put("/ai-settings")
@require_roles("HOST", "ADMIN")
def update_ai_settings_route():
    data = request.get_json(silent=True) or {}
    settings, err = save_ai_settings(data, g.current_user)
    if err:
        return jsonify({"error": err}), 400
    return jsonify({"settings": settings, "message": "AI Assistant configuration encrypted and saved."})


@aptitude_admin_api.post("/ai-settings/test")
@require_roles("HOST", "ADMIN")
def test_ai_settings_route():
    data = request.get_json(silent=True) or {}
    result, status_code = test_ai_connection(data, g.current_user)
    return jsonify(result), status_code


@aptitude_admin_api.delete("/ai-settings")
@require_roles("HOST", "ADMIN")
def delete_ai_settings_route():
    settings, err = remove_ai_configuration(g.current_user)
    if err:
        return jsonify({"error": err}), 400
    return jsonify({"settings": settings, "message": "Stored AI credentials removed and AI disabled."})


# ---------------------------------------------------------------------------
# 8. Performance Analytics
# ---------------------------------------------------------------------------
@aptitude_admin_api.get("/analytics")
@require_roles("HOST", "ADMIN")
def analytics_route():
    filters = {
        "start_date": request.args.get("start_date") or "",
        "end_date": request.args.get("end_date") or "",
        "category_id": request.args.get("category_id") or "",
    }
    return jsonify(get_admin_aptitude_analytics(filters))
