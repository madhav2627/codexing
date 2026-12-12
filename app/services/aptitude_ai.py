"""Context-aware AI Assistant for Aptitude Arena (google-genai SDK, streaming, encrypted config)."""

from collections import deque
from datetime import datetime, timezone
import json
import time
from typing import Iterator

from app.models.aptitude import AptitudeAttempt, AptitudeQuestion, AptitudeSession, AptitudeTopic
from app.models.user import User
from app.services.ai_crypto import scrub_secrets
from app.services.ai_providers import get_configured_timeout_seconds, get_provider_spec
from app.services.aptitude_admin_service import get_ai_runtime_credentials, get_ai_settings

_DAILY_AI_COUNTS: dict[tuple[int, str], int] = {}
_MINUTE_AI_WINDOWS: dict[int, deque[float]] = {}
_FORBIDDEN_STUDENT_OVERRIDE_KEYS = frozenset(
    {"provider", "model", "model_name", "api_key", "key", "encryption_key", "master_key"}
)


def get_ai_runtime_status() -> dict:
    """Return safe public AI configuration status (never returns API keys or secrets)."""
    settings = get_ai_settings()
    key_usable = bool(settings.get("api_key_usable"))
    timeout_s = int(settings.get("http_timeout_seconds") or get_configured_timeout_seconds())
    return {
        "configured": bool(key_usable and settings["enabled"]),
        "enabled": bool(settings["enabled"]),
        "key_present": bool(settings["api_key_configured"]),
        "provider": settings["provider"],
        "model": settings["model"],
        "explanation_style": settings["explanation_style"],
        "hint_behavior": settings["hint_behavior"],
        "features": settings["features"],
        "http_timeout_seconds": timeout_s,
        "frontend_timeout_ms": int(settings.get("frontend_timeout_ms") or (timeout_s + 20) * 1000),
    }


def is_ai_configured() -> bool:
    return bool(get_ai_runtime_status()["configured"])


def _user_may_view_solution(user_id: int, question_id: int, session_id: int | None = None) -> bool:
    """Allow post-submit solution guidance ONLY if user already attempted or submitted this question."""
    if session_id:
        sess = AptitudeSession.query.filter_by(id=session_id, user_id=user_id).first()
        if sess:
            if sess.status == "submitted":
                return True
            if question_id in (sess.question_ids_json or []):
                return False

    has_attempt = AptitudeAttempt.query.filter_by(
        user_id=user_id, question_id=question_id
    ).first()
    return has_attempt is not None


def _check_per_minute_limit(user_id: int, limit_per_min: int) -> bool:
    now = time.monotonic()
    dq = _MINUTE_AI_WINDOWS.setdefault(user_id, deque())
    while dq and (now - dq[0]) >= 60.0:
        dq.popleft()
    if len(dq) >= max(1, int(limit_per_min or 20)):
        return False
    dq.append(now)
    return True


def _select_student_thinking_level(ask_mode: str, explanation_style: str) -> str:
    """Pick responsive thinking depth appropriate for interactive student requests."""
    if ask_mode in ("hint", "concept", "shortcut") or explanation_style == "concise":
        return "LOW"
    return "MEDIUM"


def _prepare_ai_request(user: User, payload: dict) -> tuple[dict | None, tuple[dict, int] | None]:
    """Validate permissions, limits, cheat guard, active encrypted credential, and build prompts."""
    if not isinstance(payload, dict):
        return None, ({"error": "Invalid JSON request payload."}, 400)

    supplied_overrides = sorted(_FORBIDDEN_STUDENT_OVERRIDE_KEYS.intersection(payload.keys()))
    if supplied_overrides:
        return None, (
            {
                "configured": is_ai_configured(),
                "error": "Custom provider, model, or API key overrides are not allowed on student AI requests.",
            },
            400,
        )

    settings, api_key = get_ai_runtime_credentials()
    if not settings["enabled"]:
        return None, (
            {
                "configured": False,
                "enabled": False,
                "error": "Aptitude AI Assistant is currently disabled by an administrator.",
            },
            503,
        )

    if settings.get("decryption_error"):
        return None, (
            {
                "configured": False,
                "enabled": True,
                "error": (
                    "AI Assistant credentials cannot be unlocked right now. "
                    "Ask an administrator to verify AI_ENCRYPTION_KEY and re-save AI Settings."
                ),
            },
            503,
        )

    if not api_key:
        return None, (
            {
                "configured": False,
                "enabled": True,
                "error": (
                    "AI Assistant is disabled because no AI provider credential is active. "
                    "Built-in Hints, Solved Examples, and post-submission Solutions remain available."
                ),
            },
            503,
        )

    spec = get_provider_spec(settings["provider"])
    if not spec:
        return None, ({"configured": False, "error": "Configured AI provider is not supported on this server."}, 503)

    ask_mode = (payload.get("mode") or "concept").strip().lower()
    allowed_modes = {"concept", "hint", "explain", "shortcut", "wrong_option", "similar"}
    if ask_mode not in allowed_modes:
        return None, ({"configured": True, "error": f"Invalid AI assistant mode '{ask_mode}'."}, 400)

    if not (settings["features"] or {}).get(ask_mode, True):
        return None, (
            {
                "configured": True,
                "error": f"The '{ask_mode}' AI feature has been disabled by an administrator.",
            },
            403,
        )

    if not _check_per_minute_limit(user.id, int(settings.get("rate_limit_per_min") or 20)):
        return None, (
            {
                "configured": True,
                "error": "AI rate limit reached for this minute. Please wait a few seconds before trying again.",
            },
            429,
        )

    today_key = (user.id, datetime.now(timezone.utc).date().isoformat())
    used_today = _DAILY_AI_COUNTS.get(today_key, 0)
    if used_today >= int(settings["daily_limit"] or 50):
        return None, (
            {
                "configured": True,
                "error": "Daily AI Assistant quota reached for today. Built-in Hints and Solutions remain unlimited.",
            },
            429,
        )

    user_message = (payload.get("message") or "").strip()[:800]
    topic_slug = (payload.get("topic_slug") or "").strip()
    question_id = payload.get("question_id")
    session_id = payload.get("session_id")

    topic = AptitudeTopic.query.filter_by(slug=topic_slug).first() if topic_slug else None
    question = None
    if question_id:
        try:
            question = AptitudeQuestion.query.filter_by(id=int(question_id)).first()
            if question and not topic:
                topic = question.topic
        except (TypeError, ValueError):
            return None, ({"configured": True, "error": "Invalid question_id."}, 400)

    if not topic and not question:
        return None, ({"configured": True, "error": "Provide topic_slug or question_id for context."}, 400)

    can_reveal_solution = True
    if question and ask_mode in ("explain", "shortcut", "wrong_option"):
        can_reveal_solution = _user_may_view_solution(user.id, question.id, session_id=session_id)
        if not can_reveal_solution:
            return None, (
                {
                    "configured": True,
                    "error": (
                        "Submit your answer first before requesting the step-by-step solution, shortcut, "
                        "or why an option is wrong. Use 'Hint' mode while solving!"
                    ),
                },
                403,
            )

    style_instr = {
        "concise": "Keep explanations brief, crisp, and bulleted.",
        "step_by_step": "Break down explanations cleanly step-by-step with clear intermediate results.",
        "socratic": "Guide thoughtfully by posing small reflective checkpoints alongside steps.",
    }.get(settings["explanation_style"], "Keep explanations structured and clear.")

    hint_instr = (
        "Give a minimal 1-2 sentence intuition nudge without formulas."
        if settings["hint_behavior"] == "nudge_only"
        else "Share the single key starting formula and a brief clue."
    )

    system_prompt = (
        f"You are Codexing Aptitude Tutor. {style_instr} "
        "Support Quantitative Aptitude, Logical Reasoning, and Verbal/Grammar guidance accurately. "
        "Always honor verified database answers and never overwrite or contradict official answer keys."
    )

    context_lines = []
    if topic:
        cat_name = topic.category.name if topic.category else "Aptitude"
        context_lines.append(
            f"Category: {cat_name} | Topic: {topic.title} | Level: {topic.priority_level}"
        )
        context_lines.append(f"Concept Summary: {topic.summary}")
        if topic.formulas_rules_json:
            context_lines.append("Key Formulas/Rules: " + "; ".join(topic.formulas_rules_json[:4]))

    if question:
        context_lines.append(f"Question ({question.difficulty}, {question.question_type}): {question.prompt}")
        if question.question_type == "mcq" and question.options_json:
            opts_text = " | ".join(
                f"{chr(65 + i)}. {opt}" for i, opt in enumerate(question.options_json)
            )
            context_lines.append(f"Options: {opts_text}")

        if ask_mode == "hint":
            context_lines.append(
                f"CRITICAL INSTRUCTION: The student has NOT finished solving this question yet. {hint_instr} "
                "NEVER reveal the correct option letter, final numerical value, or answer."
            )
        elif ask_mode == "similar":
            context_lines.append(
                "Generate ONE fresh, original similar practice question (same difficulty & concept) with its short worked solution at the end."
            )
        elif can_reveal_solution:
            ans_str = (
                question.options_json[question.correct_option_index]
                if question.question_type == "mcq"
                and question.correct_option_index is not None
                and question.correct_option_index < len(question.options_json or [])
                else str(question.numerical_answer)
            )
            context_lines.append(f"Verified Official Answer (immutable): {ans_str}")
            if question.explanation:
                context_lines.append(f"Reference Explanation: {question.explanation}")
            if ask_mode == "shortcut":
                context_lines.append("Explain a fast exam shortcut (20-second method) for this exact problem.")
            elif ask_mode == "wrong_option":
                context_lines.append("Explain clearly why each distractor option is incorrect and what trap it tests.")
            else:
                context_lines.append("Provide a clear step-by-step walkthrough matching the verified answer.")

    if user_message:
        context_lines.append(f"Student follow-up request: {user_message}")
    else:
        context_lines.append(f"Requested help mode: {ask_mode}")

    model = settings["model"] or spec.default_model
    max_tokens = int(settings["max_tokens"] or 650)
    thinking_level = _select_student_thinking_level(ask_mode, settings["explanation_style"])

    return {
        "spec": spec,
        "provider": settings["provider"],
        "api_key": api_key,
        "model": model,
        "system_prompt": system_prompt,
        "user_prompt": "\n".join(context_lines),
        "max_tokens": max_tokens,
        "thinking_level": thinking_level,
        "ask_mode": ask_mode,
        "today_key": today_key,
        "used_today": used_today,
    }, None


def ask_aptitude_ai(user: User, payload: dict) -> tuple[dict, int]:
    """Generate context-aware aptitude help synchronously via official SDK / provider adapter."""
    ctx, err_resp = _prepare_ai_request(user, payload)
    if err_resp:
        return err_resp

    res = ctx["spec"].generate_text(
        ctx["api_key"],
        ctx["model"],
        ctx["system_prompt"],
        ctx["user_prompt"],
        ctx["max_tokens"],
        thinking_level=ctx["thinking_level"],
    )
    if not res.get("ok") or not res.get("text"):
        return (
            {
                "configured": True,
                "error_category": res.get("error_category") or "api_error",
                "duration_ms": res.get("duration_ms"),
                "error": scrub_secrets(
                    res.get("error") or f"{ctx['spec'].label} did not return a response.",
                    ctx["api_key"],
                ),
            },
            502,
        )

    _DAILY_AI_COUNTS[ctx["today_key"]] = ctx["used_today"] + 1
    return (
        {
            "configured": True,
            "mode": ctx["ask_mode"],
            "provider": ctx["provider"],
            "model": ctx["model"],
            "thinking_level": ctx["thinking_level"],
            "duration_ms": res.get("duration_ms"),
            "reply": res["text"],
        },
        200,
    )


def stream_aptitude_ai(user: User, payload: dict) -> tuple[Iterator[str] | None, tuple[dict, int] | None]:
    """Stream Server-Sent Events (SSE) for student AI Tutor conversations."""
    ctx, err_resp = _prepare_ai_request(user, payload)
    if err_resp:
        return None, err_resp

    def _sse_generator() -> Iterator[str]:
        yield f"event: meta\ndata: {json.dumps({'provider': ctx['provider'], 'model': ctx['model'], 'mode': ctx['ask_mode'], 'thinking_level': ctx['thinking_level']})}\n\n"
        try:
            for ev in ctx["spec"].stream_text(
                ctx["api_key"],
                ctx["model"],
                ctx["system_prompt"],
                ctx["user_prompt"],
                ctx["max_tokens"],
                thinking_level=ctx["thinking_level"],
            ):
                ev_type = ev.get("type")
                if ev_type == "chunk" and ev.get("text"):
                    yield f"event: chunk\ndata: {json.dumps({'text': ev['text']})}\n\n"
                elif ev_type == "error":
                    err_payload = {
                        "error": scrub_secrets(ev.get("error") or "Streaming failed.", ctx["api_key"]),
                        "error_category": ev.get("error_category") or "api_error",
                    }
                    yield f"event: error\ndata: {json.dumps(err_payload)}\n\n"
                    return
                elif ev_type == "done":
                    _DAILY_AI_COUNTS[ctx["today_key"]] = ctx["used_today"] + 1
                    yield f"event: done\ndata: {json.dumps({'duration_ms': ev.get('duration_ms'), 'text': ev.get('text') or ''})}\n\n"
                    return
        except Exception as exc:
            err_payload = {
                "error": scrub_secrets(str(exc), ctx["api_key"])[:220],
                "error_category": "network_error",
            }
            yield f"event: error\ndata: {json.dumps(err_payload)}\n\n"

    return _sse_generator(), None
