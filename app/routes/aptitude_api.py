"""REST API endpoints for Codexing Aptitude Arena."""

from flask import Blueprint, Response, g, jsonify, request, stream_with_context
from sqlalchemy import func

from app.auth.security import login_required, require_roles
from app.extensions import db, limiter
from app.models.aptitude import (
    AptitudeAttempt,
    AptitudeCategory,
    AptitudeModule,
    AptitudeQuestion,
    AptitudeSession,
    AptitudeTopic,
    AptitudeTopicProgress,
)
from app.services.aptitude_ai import ask_aptitude_ai, get_ai_runtime_status, is_ai_configured, stream_aptitude_ai
from app.services.aptitude_service import (
    build_question_hint,
    create_aptitude_session,
    get_aptitude_dashboard,
    get_aptitude_leaderboard,
    get_session_payload,
    mark_topic_concept_read,
    save_session_state,
    submit_aptitude_session,
    submit_single_question_attempt,
)


aptitude_api = Blueprint("aptitude_api", __name__, url_prefix="/api/aptitude")


@aptitude_api.get("/dashboard")
@login_required()
def aptitude_dashboard():
    return jsonify(get_aptitude_dashboard(g.current_user))


@aptitude_api.get("/categories")
@login_required()
def list_categories():
    data = get_aptitude_dashboard(g.current_user)
    return jsonify({"categories": data["categories"]})


@aptitude_api.get("/categories/<slug>")
@login_required()
def category_detail(slug: str):
    cat = AptitudeCategory.query.filter_by(slug=slug, status="published").first()
    if not cat:
        return jsonify({"error": "Aptitude category not found."}), 404

    diff_filter = (request.args.get("difficulty") or "").strip().lower()
    priority_filter = (request.args.get("priority") or "").strip().lower()
    status_filter = (request.args.get("status") or "").strip().lower()
    search = (request.args.get("search") or "").strip().lower()

    modules = (
        AptitudeModule.query.filter_by(category_id=cat.id)
        .order_by(AptitudeModule.sort_order)
        .all()
    )
    topics = (
        AptitudeTopic.query.filter_by(category_id=cat.id, is_published=True)
        .order_by(AptitudeTopic.topic_number)
        .all()
    )

    prog_map = {
        p.topic_id: p
        for p in AptitudeTopicProgress.query.filter_by(user_id=g.current_user.id).all()
    }

    q_query = (
        db.session.query(
            AptitudeQuestion.topic_id,
            AptitudeQuestion.difficulty,
            func.count(AptitudeQuestion.id),
        )
        .filter(AptitudeQuestion.category_id == cat.id, AptitudeQuestion.is_active.is_(True))
        .group_by(AptitudeQuestion.topic_id, AptitudeQuestion.difficulty)
        .all()
    )
    q_counts_by_topic: dict[int, dict] = {}
    for tid, diff, cnt in q_query:
        bucket = q_counts_by_topic.setdefault(
            tid, {"total": 0, "easy": 0, "medium": 0, "hard": 0}
        )
        bucket[diff] = int(cnt)
        bucket["total"] += int(cnt)

    mod_map = {
        m.id: {**m.to_dict(), "topics": [], "completed_count": 0}
        for m in modules
    }

    total_topics = len(topics)
    completed_topics = 0
    matched_topics = 0

    for t in topics:
        p = prog_map.get(t.id)
        st = p.status if p else "not_started"
        if st == "completed":
            completed_topics += 1
            if t.module_id in mod_map:
                mod_map[t.module_id]["completed_count"] += 1

        if priority_filter and priority_filter != "all" and t.priority_level.lower() != priority_filter:
            continue
        if status_filter and status_filter != "all" and st != status_filter:
            continue
        if search and search not in t.title.lower() and search not in t.summary.lower():
            continue

        qc = q_counts_by_topic.get(t.id, {"total": 0, "easy": 0, "medium": 0, "hard": 0})
        if diff_filter in ("easy", "medium", "hard") and qc.get(diff_filter, 0) == 0:
            continue

        matched_topics += 1
        if t.module_id in mod_map:
            mod_map[t.module_id]["topics"].append(
                {
                    **t.to_dict(include_content=False),
                    "question_counts": qc,
                    "progress": p.to_dict() if p else None,
                }
            )

    modules_out = [m for m in mod_map.values() if m["topics"] or not (search or priority_filter or status_filter or diff_filter)]
    return jsonify(
        {
            "category": cat.to_dict(),
            "stats": {
                "total_topics": total_topics,
                "completed_topics": completed_topics,
                "matched_topics": matched_topics,
                "progress_pct": round(100.0 * completed_topics / max(1, total_topics), 1),
            },
            "modules": modules_out,
        }
    )


@aptitude_api.get("/topics/<slug>")
@login_required()
def topic_detail(slug: str):
    topic = AptitudeTopic.query.filter_by(slug=slug, is_published=True).first()
    if not topic or (topic.category and topic.category.status != "published"):
        return jsonify({"error": "Aptitude topic not found."}), 404

    diff_filter = (request.args.get("difficulty") or "all").strip().lower()
    questions_q = AptitudeQuestion.query.filter_by(topic_id=topic.id, is_active=True)
    if diff_filter in ("easy", "medium", "hard"):
        questions_q = questions_q.filter_by(difficulty=diff_filter)
    questions = questions_q.order_by(AptitudeQuestion.id).all()

    user_attempts = (
        AptitudeAttempt.query.filter_by(user_id=g.current_user.id, topic_id=topic.id)
        .order_by(AptitudeAttempt.created_at.desc())
        .all()
    )
    latest_by_qid: dict[int, AptitudeAttempt] = {}
    for att in user_attempts:
        if att.question_id not in latest_by_qid:
            latest_by_qid[att.question_id] = att

    prereqs = []
    if topic.prerequisite_slugs_json:
        p_rows = AptitudeTopic.query.filter(
            AptitudeTopic.slug.in_(topic.prerequisite_slugs_json)
        ).all()
        prereqs = [{"slug": pr.slug, "title": pr.title} for pr in p_rows]

    prog = AptitudeTopicProgress.query.filter_by(
        user_id=g.current_user.id, topic_id=topic.id
    ).first()

    qs_out = []
    for q in questions:
        att = latest_by_qid.get(q.id)
        # Never expose answers or explanations until the user has attempted the question
        q_dict = q.to_dict(include_solution=(att is not None))
        q_dict["user_attempt"] = (
            {
                "is_correct": att.is_correct,
                "selected_option_index": att.selected_option_index,
                "numerical_input": att.numerical_input,
                "points_awarded": att.points_awarded,
            }
            if att
            else None
        )
        qs_out.append(q_dict)

    # Previous / next sibling topics inside same category for quick navigation
    prev_topic = (
        AptitudeTopic.query.filter(
            AptitudeTopic.category_id == topic.category_id,
            AptitudeTopic.topic_number < topic.topic_number,
            AptitudeTopic.is_published.is_(True),
        )
        .order_by(AptitudeTopic.topic_number.desc())
        .first()
    )
    next_topic = (
        AptitudeTopic.query.filter(
            AptitudeTopic.category_id == topic.category_id,
            AptitudeTopic.topic_number > topic.topic_number,
            AptitudeTopic.is_published.is_(True),
        )
        .order_by(AptitudeTopic.topic_number.asc())
        .first()
    )

    return jsonify(
        {
            "topic": {
                **topic.to_dict(include_content=True),
                "prerequisites": prereqs,
            },
            "progress": prog.to_dict() if prog else None,
            "questions": qs_out,
            "ai_configured": is_ai_configured(),
            "neighbors": {
                "prev": {"slug": prev_topic.slug, "title": prev_topic.title} if prev_topic else None,
                "next": {"slug": next_topic.slug, "title": next_topic.title} if next_topic else None,
            },
        }
    )


@aptitude_api.post("/topics/<slug>/concept-read")
@login_required()
def mark_concept_read(slug: str):
    topic = AptitudeTopic.query.filter_by(slug=slug, is_published=True).first()
    if not topic:
        return jsonify({"error": "Aptitude topic not found."}), 404
    prog = mark_topic_concept_read(g.current_user.id, topic)
    return jsonify({"progress": prog.to_dict()})


@aptitude_api.get("/questions/<int:question_id>/hint")
@login_required()
def get_question_hint(question_id: int):
    question = AptitudeQuestion.query.filter_by(id=question_id, is_active=True).first()
    if not question:
        return jsonify({"error": "Question not found."}), 404
    return jsonify({"question_id": question.id, "hint": build_question_hint(question)})


@aptitude_api.post("/questions/<int:question_id>/attempt")
@login_required()
def attempt_question(question_id: int):
    question = AptitudeQuestion.query.filter_by(id=question_id, is_active=True).first()
    if not question:
        return jsonify({"error": "Question not found."}), 404

    payload = request.get_json(silent=True) or {}
    result, err = submit_single_question_attempt(
        g.current_user,
        question,
        selected_option_index=payload.get("selected_option_index"),
        numerical_input=payload.get("numerical_input"),
        time_spent_seconds=payload.get("time_spent_seconds") or 0,
        hint_used=bool(payload.get("hint_used")),
        mode=(payload.get("mode") or "topic_practice"),
    )
    if err:
        return jsonify({"error": err}), 400
    return jsonify(result)


@aptitude_api.post("/sessions")
@login_required()
def launch_session():
    payload = request.get_json(silent=True) or {}
    mode = payload.get("mode") or "topic_practice"
    session, err = create_aptitude_session(g.current_user, mode, payload)
    if err:
        return jsonify({"error": err}), 400
    return jsonify(get_session_payload(g.current_user, session)), 201


@aptitude_api.get("/sessions/<int:session_id>")
@login_required()
def get_session(session_id: int):
    session = AptitudeSession.query.filter_by(
        id=session_id, user_id=g.current_user.id
    ).first()
    if not session:
        return jsonify({"error": "Aptitude session not found."}), 404
    data = get_session_payload(g.current_user, session)
    data["ai_configured"] = is_ai_configured()
    return jsonify(data)


@aptitude_api.patch("/sessions/<int:session_id>/state")
@login_required()
def update_session(session_id: int):
    session = AptitudeSession.query.filter_by(
        id=session_id, user_id=g.current_user.id
    ).first()
    if not session:
        return jsonify({"error": "Aptitude session not found."}), 404
    payload = request.get_json(silent=True) or {}
    data, err = save_session_state(g.current_user, session, payload)
    if err:
        return jsonify({"error": err}), 400
    return jsonify(data)


@aptitude_api.post("/sessions/<int:session_id>/submit")
@login_required()
def submit_session(session_id: int):
    session = AptitudeSession.query.filter_by(
        id=session_id, user_id=g.current_user.id
    ).first()
    if not session:
        return jsonify({"error": "Aptitude session not found."}), 404
    payload = request.get_json(silent=True) or {}
    data, err = submit_aptitude_session(g.current_user, session, payload)
    if err:
        return jsonify({"error": err}), 400
    return jsonify(data)


@aptitude_api.get("/leaderboard")
@login_required()
def aptitude_leaderboard():
    return jsonify({"leaderboard": get_aptitude_leaderboard(25)})


@aptitude_api.get("/ai/status")
@login_required()
def ai_status():
    return jsonify(get_ai_runtime_status())


@aptitude_api.post("/ai/ask")
@login_required()
@limiter.limit("20 per minute")
def ai_ask():
    payload = request.get_json(silent=True) or {}
    data, status_code = ask_aptitude_ai(g.current_user, payload)
    return jsonify(data), status_code


@aptitude_api.post("/ai/stream")
@login_required()
@limiter.limit("20 per minute")
def ai_stream():
    payload = request.get_json(silent=True) or {}
    gen, err_resp = stream_aptitude_ai(g.current_user, payload)
    if err_resp:
        data, status_code = err_resp
        return jsonify(data), status_code
    return Response(
        stream_with_context(gen),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


# ---------------------------------------------------------------------------
# Expandable Admin Content Endpoints (Add new topics & questions easily)
# ---------------------------------------------------------------------------
@aptitude_api.post("/admin/topics")
@login_required()
@require_roles("HOST", "ADMIN")
def admin_create_topic():
    payload = request.get_json(silent=True) or {}
    cat_slug = (payload.get("category_slug") or "").strip()
    mod_code = (payload.get("module_code") or "A").strip().upper()
    slug = (payload.get("slug") or "").strip().lower()
    title = (payload.get("title") or "").strip()

    if not cat_slug or not slug or not title:
        return jsonify({"error": "category_slug, slug, and title are required."}), 400

    cat = AptitudeCategory.query.filter_by(slug=cat_slug).first()
    if not cat:
        return jsonify({"error": "Category not found."}), 404
    mod = AptitudeModule.query.filter_by(category_id=cat.id, code=mod_code).first()
    if not mod:
        return jsonify({"error": f"Module '{mod_code}' not found in '{cat_slug}'."}), 404
    if AptitudeTopic.query.filter_by(slug=slug).first():
        return jsonify({"error": f"Topic slug '{slug}' already exists."}), 409

    next_num = (
        db.session.query(func.coalesce(func.max(AptitudeTopic.topic_number), 0))
        .filter_by(category_id=cat.id)
        .scalar()
        + 1
    )
    topic = AptitudeTopic(
        category_id=cat.id,
        module_id=mod.id,
        topic_number=int(payload.get("topic_number") or next_num),
        slug=slug,
        title=title,
        summary=(payload.get("summary") or "")[:255],
        priority_level=(payload.get("priority_level") or "Intermediate"),
        prerequisite_slugs_json=list(payload.get("prerequisites") or []),
        definition=(payload.get("definition") or ""),
        formulas_rules_json=list(payload.get("formulas_rules") or []),
        step_by_step_method=(payload.get("step_by_step_method") or ""),
        shortcuts_json=list(payload.get("shortcuts") or []),
        solved_examples_json=list(payload.get("solved_examples") or []),
        common_mistakes_json=list(payload.get("common_mistakes") or []),
        exam_tips_json=list(payload.get("exam_tips") or []),
        sort_order=int(payload.get("topic_number") or next_num),
    )
    db.session.add(topic)
    db.session.commit()
    return jsonify({"topic": topic.to_dict(include_content=True)}), 201


@aptitude_api.post("/admin/questions")
@login_required()
@require_roles("HOST", "ADMIN")
def admin_create_question():
    payload = request.get_json(silent=True) or {}
    topic_slug = (payload.get("topic_slug") or "").strip()
    topic = AptitudeTopic.query.filter_by(slug=topic_slug).first()
    if not topic:
        return jsonify({"error": "Target topic not found."}), 404

    qtype = (payload.get("question_type") or "mcq").strip().lower()
    diff = (payload.get("difficulty") or "medium").strip().lower()
    prompt = (payload.get("prompt") or "").strip()
    if qtype not in ("mcq", "numerical") or diff not in ("easy", "medium", "hard") or not prompt:
        return jsonify({"error": "Valid question_type, difficulty, and prompt are required."}), 400

    options = list(payload.get("options") or [])
    correct_idx = payload.get("correct_option_index")
    num_ans = payload.get("numerical_answer")
    if qtype == "mcq" and (len(options) < 2 or correct_idx is None or not (0 <= int(correct_idx) < len(options))):
        return jsonify({"error": "MCQ requires options list and valid correct_option_index."}), 400
    if qtype == "numerical" and num_ans is None:
        return jsonify({"error": "Numerical question requires numerical_answer."}), 400

    q_count = AptitudeQuestion.query.filter_by(topic_id=topic.id).count()
    qslug = (payload.get("slug") or f"{topic.slug}-custom-{q_count + 1}").strip().lower()
    if AptitudeQuestion.query.filter_by(slug=qslug).first():
        return jsonify({"error": f"Question slug '{qslug}' already exists."}), 409

    xp_map = {"easy": 2, "medium": 4, "hard": 6}
    q = AptitudeQuestion(
        topic_id=topic.id,
        category_id=topic.category_id,
        slug=qslug,
        question_type=qtype,
        difficulty=diff,
        prompt=prompt,
        visual_spec_json=payload.get("visual_spec"),
        options_json=options if qtype == "mcq" else [],
        correct_option_index=int(correct_idx) if qtype == "mcq" else None,
        numerical_answer=float(num_ans) if qtype == "numerical" else None,
        numerical_tolerance=float(payload.get("numerical_tolerance") or 0.01),
        hint=payload.get("hint") or "",
        explanation=payload.get("explanation") or "",
        approach=payload.get("approach") or "",
        shortcut=payload.get("shortcut") or "",
        wrong_options_note=payload.get("wrong_options_note") or "",
        xp_value=int(payload.get("xp_value") or xp_map.get(diff, 3)),
    )
    db.session.add(q)
    db.session.commit()
    return jsonify({"question": q.to_dict(include_solution=True)}), 201
