from flask import Blueprint, g, jsonify, request

from app.auth.security import login_required
from app.compiler.service import get_active_compiler_mode, run_code
from app.extensions import db, limiter
from app.models.community import CodeSnippet, IDESession
from app.models.language import Language

compiler_api = Blueprint("compiler_api", __name__, url_prefix="/api")


@compiler_api.get("/ide/workspace")
@login_required()
def get_ide_workspace():
    user = g.current_user
    langs = Language.query.filter_by(is_enabled=True).order_by(Language.sort_order).all()
    snippets = (
        CodeSnippet.query.filter_by(user_id=user.id)
        .order_by(CodeSnippet.updated_at.desc())
        .limit(50)
        .all()
    )
    sessions = (
        IDESession.query.filter_by(user_id=user.id)
        .order_by(IDESession.updated_at.desc())
        .limit(20)
        .all()
    )
    return jsonify(
        {
            "compiler_mode": get_active_compiler_mode(),
            "languages": [l.to_dict() for l in langs],
            "default_language": user.preferred_language.slug if user.preferred_language else "python",
            "snippets": [s.to_dict() for s in snippets],
            "sessions": [s.to_dict() for s in sessions],
        }
    )


@compiler_api.post("/compiler/run")
@login_required()
@limiter.limit("30 per minute")
def ide_run_code():
    user = g.current_user
    data = request.get_json(silent=True) or {}
    lang_slug = (data.get("language") or "python").strip().lower()
    code = data.get("code") or ""
    stdin = data.get("stdin") or ""
    session_id = data.get("session_id")
    session_title = (data.get("session_title") or "Practice Session").strip()[:140]

    if not code.strip():
        return jsonify({"error": "Editor is empty. Write some code to run."}), 400
    if len(code) > 65536:
        return jsonify({"error": "Code exceeds maximum size limit (64KB)."}), 400

    language = Language.query.filter_by(slug=lang_slug, is_enabled=True).first()
    if not language:
        return jsonify({"error": f"Language '{lang_slug}' is not supported or enabled."}), 400

    res = run_code(language=language, code=code, stdin=stdin)

    # Save / update IDE session history
    ide_sess = None
    if session_id:
        ide_sess = IDESession.query.filter_by(id=int(session_id), user_id=user.id).first()
    if not ide_sess:
        ide_sess = IDESession(user_id=user.id, language_id=language.id, title=session_title)
        db.session.add(ide_sess)

    ide_sess.language_id = language.id
    ide_sess.title = session_title
    ide_sess.code = code
    ide_sess.stdin = stdin
    ide_sess.last_output = (res.stdout or res.stderr or res.compile_output or res.error_detail)[:4000]
    ide_sess.last_status = res.status
    db.session.commit()

    return jsonify(
        {
            "status": res.status,
            "stdout": res.stdout,
            "stderr": res.stderr,
            "compile_output": res.compile_output,
            "time_ms": res.time_ms,
            "memory_kb": res.memory_kb,
            "error_detail": res.error_detail,
            "execution_engine": res.engine,
            "session": ide_sess.to_dict(),
        }
    )


@compiler_api.post("/ide/snippets")
@login_required()
def create_snippet():
    user = g.current_user
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    code = data.get("code") or ""
    stdin = data.get("stdin") or ""
    lang_slug = (data.get("language") or "python").strip().lower()

    if not title:
        return jsonify({"error": "Snippet title is required."}), 400
    language = Language.query.filter_by(slug=lang_slug, is_enabled=True).first()
    if not language:
        return jsonify({"error": "Invalid programming language."}), 400

    snippet = CodeSnippet(
        user_id=user.id,
        language_id=language.id,
        title=title[:140],
        code=code,
        stdin=stdin,
    )
    db.session.add(snippet)
    db.session.commit()
    return jsonify({"message": "Snippet saved.", "snippet": snippet.to_dict()}), 201


@compiler_api.put("/ide/snippets/<int:snippet_id>")
@login_required()
def update_snippet(snippet_id: int):
    snippet = CodeSnippet.query.filter_by(id=snippet_id, user_id=g.current_user.id).first()
    if not snippet:
        return jsonify({"error": "Snippet not found."}), 404
    data = request.get_json(silent=True) or {}
    if "title" in data and str(data["title"]).strip():
        snippet.title = str(data["title"]).strip()[:140]
    if "code" in data:
        snippet.code = data["code"]
    if "stdin" in data:
        snippet.stdin = data["stdin"]
    if "language" in data:
        lang = Language.query.filter_by(slug=str(data["language"]).strip().lower()).first()
        if lang:
            snippet.language_id = lang.id
    db.session.commit()
    return jsonify({"message": "Snippet updated.", "snippet": snippet.to_dict()})


@compiler_api.delete("/ide/snippets/<int:snippet_id>")
@login_required()
def delete_snippet(snippet_id: int):
    snippet = CodeSnippet.query.filter_by(id=snippet_id, user_id=g.current_user.id).first()
    if not snippet:
        return jsonify({"error": "Snippet not found."}), 404
    db.session.delete(snippet)
    db.session.commit()
    return jsonify({"message": "Snippet deleted."})
