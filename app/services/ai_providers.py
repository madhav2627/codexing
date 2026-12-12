"""Extensible AI provider registry powered by the official Google Gen AI SDK (`google-genai`).

Supports Google Gemini (`gemini-4-hydrogen`, `gemini-2.5-flash`, `gemini-2.0-flash`, etc.)
using native `x-goog-api-key` authentication (both `AQ.` auth keys and `AIza` keys) via
`google-genai` SDK, plus OpenRouter as an extensible provider adapter.
"""
from __future__ import annotations

from dataclasses import dataclass
import logging
import random
import re
import time
from typing import Any, Callable, Iterator

from flask import current_app
from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types
import httpx2
import requests

from app.services.ai_crypto import scrub_secrets

_AI_LOGGER = logging.getLogger("codexing.ai")
DEFAULT_AI_TIMEOUT_SECONDS = 120
DEFAULT_RETRY_ATTEMPTS = 3


@dataclass(frozen=True)
class ProviderSpec:
    id: str
    label: str
    default_model: str
    model_placeholder: str
    model_hint: str
    key_placeholder: str
    key_hint: str
    validate_model: Callable[[str], tuple[str | None, str | None]]
    validate_key: Callable[[str], str | None]
    test_connection: Callable[..., dict]
    generate_text: Callable[..., dict]
    stream_text: Callable[..., Iterator[dict]]


def get_configured_timeout_seconds(override: int | None = None) -> int:
    if override is not None:
        return max(5, min(int(override), 300))
    try:
        cfg_val = current_app.config.get("AI_HTTP_TIMEOUT_SECONDS", DEFAULT_AI_TIMEOUT_SECONDS)
    except RuntimeError:
        cfg_val = DEFAULT_AI_TIMEOUT_SECONDS
    return max(15, min(int(cfg_val or DEFAULT_AI_TIMEOUT_SECONDS), 300))


def _resp_ok(resp) -> bool:
    if hasattr(resp, "ok"):
        return bool(resp.ok)
    code = getattr(resp, "status_code", 500)
    return 200 <= int(code) < 300


def _sanitize_http_error(resp: requests.Response, api_key: str, default_msg: str) -> str:
    detail = ""
    try:
        payload = resp.json()
        if isinstance(payload, dict):
            err_obj = payload.get("error")
            if isinstance(err_obj, dict):
                detail = str(err_obj.get("message") or "")
            elif isinstance(err_obj, str):
                detail = err_obj
            elif payload.get("message"):
                detail = str(payload.get("message"))
    except Exception:
        detail = ""
    msg = detail.strip() or default_msg
    return scrub_secrets(msg, api_key)[:260]


# ---------------------------------------------------------------------------
# Google Gemini Adapter (Official google-genai SDK)
# ---------------------------------------------------------------------------
_GEMINI_MODEL_RE = re.compile(r"^(?:gemini|learnlm|gemma)[a-z0-9._-]{1,100}$", re.IGNORECASE)


def _validate_gemini_model(model_name: str) -> tuple[str | None, str | None]:
    raw = (model_name or "").strip()
    if raw.lower().startswith("models/"):
        raw = raw[7:].strip()
    if not raw:
        return None, "Gemini model ID cannot be blank."
    if "/" in raw:
        return None, "Gemini model IDs cannot contain '/' (for example, use 'gemini-4-hydrogen' or 'gemini-2.0-flash')."
    if not _GEMINI_MODEL_RE.match(raw):
        return None, "Invalid Gemini model ID. Expected a Gemini family model name such as 'gemini-4-hydrogen' or 'gemini-2.5-flash'."
    return raw, None


def _validate_gemini_key(api_key: str) -> str | None:
    key = api_key if api_key is not None else ""
    if not key or not key.strip():
        return "Gemini API key cannot be blank."
    if any(ch.isspace() or ord(ch) < 32 for ch in key):
        return "API key must not contain spaces, tabs, or line breaks."
    if key.lower().startswith("bearer "):
        return "Do not include 'Bearer '; enter only the Gemini API key (authenticated natively via x-goog-api-key)."
    if key.startswith(("sk-or-", "sk-ant-", "sk-proj-", "sk-")):
        return "The entered key belongs to another AI provider, not Google Gemini."
    if len(key) < 12:
        return "Gemini API key appears incomplete. Enter the full key from Google AI Studio (supports AQ. and AIza formats)."
    return None


def _supports_thinking_level(model_name: str) -> bool:
    low = (model_name or "").strip().lower()
    return low.startswith(("gemini-4", "gemini-3", "gemini-2.5"))


def _resolve_thinking_level(level_name: str | None):
    norm = (level_name or "LOW").strip().upper()
    mapping = {
        "LOW": genai_types.ThinkingLevel.LOW,
        "MEDIUM": genai_types.ThinkingLevel.MEDIUM,
        "HIGH": genai_types.ThinkingLevel.HIGH,
        "MINIMAL": genai_types.ThinkingLevel.MINIMAL,
    }
    return mapping.get(norm, genai_types.ThinkingLevel.LOW)


def _build_gemini_config(
    model_name: str,
    *,
    max_output_tokens: int,
    temperature: float,
    system_instruction: str | None = None,
    thinking_level: str | None = "LOW",
    use_thinking: bool = True,
) -> genai_types.GenerateContentConfig:
    kwargs: dict[str, Any] = {
        "temperature": temperature,
        "max_output_tokens": int(max_output_tokens),
    }
    if system_instruction:
        kwargs["system_instruction"] = system_instruction
    if use_thinking and _supports_thinking_level(model_name):
        kwargs["thinking_config"] = genai_types.ThinkingConfig(
            thinking_level=_resolve_thinking_level(thinking_level)
        )
    return genai_types.GenerateContentConfig(**kwargs)


def _default_gemini_client_factory(api_key: str, timeout_seconds: int, api_version: str = "v1beta"):
    # `HttpOptions.timeout` in google-genai is in MILLISECONDS.
    # Setting `retry_options(attempts=1)` delegates bounded exponential backoff to our explicit retry loop.
    return genai.Client(
        api_key=api_key,
        http_options=genai_types.HttpOptions(
            api_version=api_version,
            timeout=int(timeout_seconds) * 1000,
            retry_options=genai_types.HttpRetryOptions(attempts=1),
        ),
    )


def _extract_response_text(resp: Any) -> str:
    """Extract non-thought text cleanly from a google-genai response or chunk."""
    candidates = getattr(resp, "candidates", None) or []
    parts_out: list[str] = []
    if candidates:
        content = getattr(candidates[0], "content", None)
        parts = getattr(content, "parts", None) or []
        for p in parts:
            if getattr(p, "thought", False):
                continue
            txt = getattr(p, "text", None)
            if txt:
                parts_out.append(str(txt))
        if parts_out:
            return "".join(parts_out).strip()
    raw_txt = getattr(resp, "text", None)
    return str(raw_txt or "").strip()


def _extract_chunk_delta(chunk: Any) -> str:
    candidates = getattr(chunk, "candidates", None) or []
    if candidates:
        content = getattr(candidates[0], "content", None)
        parts = getattr(content, "parts", None) or []
        deltas = [str(getattr(p, "text", "")) for p in parts if not getattr(p, "thought", False) and getattr(p, "text", None)]
        if deltas:
            return "".join(deltas)
    raw = getattr(chunk, "text", None)
    return str(raw or "") if raw else ""


def _classify_gemini_exception(exc: Exception, api_key: str, model_name: str, timeout_seconds: int) -> tuple[str, str, int | None, bool]:
    """Classify Google Gen AI SDK and transport errors accurately into actionable admin categories."""
    if isinstance(exc, (httpx2.TimeoutException, TimeoutError, requests.Timeout)):
        return (
            "timeout",
            f"Timeout: Request to Gemini model '{model_name}' exceeded {timeout_seconds}s.",
            None,
            True,
        )

    if isinstance(exc, (httpx2.NetworkError, httpx2.RemoteProtocolError, httpx2.TransportError, ConnectionError, OSError)):
        detail = scrub_secrets(str(exc), api_key)[:180]
        return (
            "network_error",
            f"Network error contacting Google Gemini ({model_name}): {detail}",
            None,
            True,
        )

    if isinstance(exc, genai_errors.APIError) or hasattr(exc, "code"):
        code = int(getattr(exc, "code", 0) or 0) or None
        status_str = str(getattr(exc, "status", "") or "").upper()
        raw_msg = str(getattr(exc, "message", "") or str(exc))
        detail = scrub_secrets(raw_msg, api_key).strip()
        lower = detail.lower()
        resp_json = getattr(exc, "response_json", None) or {}
        err_dict = resp_json.get("error") if isinstance(resp_json, dict) else {}
        reasons = {
            str(d.get("reason", "")).upper()
            for d in ((err_dict or {}).get("details") or [])
            if isinstance(d, dict)
        }
        if not status_str and isinstance(err_dict, dict):
            status_str = str(err_dict.get("status") or "").upper()

        if code == 400:
            if "API_KEY_INVALID" in reasons or "api key" in lower or "api_key" in lower:
                return (
                    "invalid_api_key",
                    "Invalid API key (HTTP 400): Google Gemini rejected this credential. Verify the complete AQ. or AIza key from Google AI Studio.",
                    400,
                    False,
                )
            if "thinking" in lower and ("not supported" in lower or "invalid" in lower):
                return (
                    "thinking_config_unsupported",
                    detail[:220],
                    400,
                    False,
                )
            if "model" in lower and ("not found" in lower or "not supported" in lower or "invalid" in lower):
                return (
                    "unavailable_model",
                    f"Unavailable model '{model_name}' (HTTP 400): {detail[:200]}",
                    400,
                    False,
                )
            return (
                "bad_request",
                f"Gemini rejected request for '{model_name}' (HTTP 400): {detail[:220]}",
                400,
                False,
            )

        if code == 401 or status_str == "UNAUTHENTICATED":
            return (
                "invalid_api_key",
                f"Invalid credentials (HTTP 401): Gemini authentication failed. {detail[:180]}".strip(),
                401,
                False,
            )

        if code == 403 or status_str == "PERMISSION_DENIED":
            return (
                "permission_denied",
                f"Permission denied (HTTP 403): Check Google AI Studio / Cloud API restrictions and key permissions. {detail[:180]}".strip(),
                403,
                False,
            )

        if code == 404 or status_str == "NOT_FOUND":
            return (
                "unavailable_model",
                f"Unavailable model '{model_name}' (HTTP 404): Model was not found or is inaccessible with this key.",
                404,
                False,
            )

        if code == 429 or status_str == "RESOURCE_EXHAUSTED":
            return (
                "quota_exceeded",
                f"Quota exceeded (HTTP 429): Rate limit or project quota reached for '{model_name}'. {detail[:180]}".strip(),
                429,
                True,
            )

        if (code and code >= 500) or status_str in ("UNAVAILABLE", "INTERNAL", "DEADLINE_EXCEEDED"):
            return (
                "server_overload",
                f"Server overload (HTTP {code or 503}): Google Gemini service is temporarily overloaded. {detail[:160]}".strip(),
                code or 503,
                True,
            )

        return (
            "api_error",
            f"Gemini API error (HTTP {code or 'unknown'}): {detail[:220]}",
            code,
            False,
        )

    lower_s = str(exc).lower()
    if "timed out" in lower_s or "timeout" in lower_s:
        return (
            "timeout",
            f"Timeout: Gemini request exceeded {timeout_seconds}s.",
            None,
            True,
        )

    return (
        "unknown_error",
        scrub_secrets(f"Gemini unexpected error: {exc}", api_key)[:220],
        None,
        False,
    )


def _execute_gemini_with_retry(
    operation: Callable[[bool], Any],
    *,
    api_key: str,
    model_name: str,
    timeout_seconds: int,
    max_attempts: int = DEFAULT_RETRY_ATTEMPTS,
    base_delay: float = 0.8,
    sleep_fn: Callable[[float], None] | None = None,
) -> tuple[Any, dict]:
    """Run a Gemini SDK operation with bounded exponential backoff on transient/429/5xx failures only."""
    sleeper = sleep_fn or time.sleep
    t_start = time.monotonic()
    attempts_made = 0
    use_thinking = True
    last_cat = "unknown_error"
    last_msg = "Request failed."
    last_status: int | None = None

    for idx in range(max(1, int(max_attempts))):
        attempts_made = idx + 1
        try:
            result = operation(use_thinking)
            duration_ms = max(1, round((time.monotonic() - t_start) * 1000))
            return result, {
                "ok": True,
                "error_category": "none",
                "http_status": 200,
                "attempts": attempts_made,
                "duration_ms": duration_ms,
                "message": "",
            }
        except Exception as exc:
            cat, msg, status_code, retryable = _classify_gemini_exception(exc, api_key, model_name, timeout_seconds)
            # Older non-thinking models (e.g. gemini-2.0-flash) gracefully drop thinking_config once
            if cat == "thinking_config_unsupported" and use_thinking:
                use_thinking = False
                continue

            last_cat, last_msg, last_status = cat, msg, status_code
            if (not retryable) or (attempts_made >= max_attempts):
                break
            delay = min(8.0, base_delay * (2 ** idx)) + random.uniform(0.0, 0.25)
            sleeper(delay)

    duration_ms = max(1, round((time.monotonic() - t_start) * 1000))
    return None, {
        "ok": False,
        "error_category": last_cat,
        "http_status": last_status,
        "attempts": attempts_made,
        "duration_ms": duration_ms,
        "message": scrub_secrets(last_msg, api_key),
    }


def _close_client_safely(client: Any) -> None:
    try:
        close_fn = getattr(client, "close", None)
        if callable(close_fn):
            close_fn()
    except Exception:
        pass


def _test_gemini_connection(
    api_key: str,
    model_name: str,
    *,
    timeout_seconds: int | None = None,
    client_factory=None,
    sleep_fn=None,
    **_ignored,
) -> dict:
    timeout_s = get_configured_timeout_seconds(timeout_seconds)
    factory = client_factory or _default_gemini_client_factory
    client = factory(api_key, timeout_s, "v1beta")

    def _probe(use_thinking: bool):
        cfg = _build_gemini_config(
            model_name,
            max_output_tokens=256,
            temperature=0.0,
            thinking_level="LOW",
            use_thinking=use_thinking,
        )
        return client.models.generate_content(
            model=model_name,
            contents="Reply with OK",
            config=cfg,
        )

    try:
        resp, meta = _execute_gemini_with_retry(
            _probe,
            api_key=api_key,
            model_name=model_name,
            timeout_seconds=timeout_s,
            max_attempts=DEFAULT_RETRY_ATTEMPTS,
            sleep_fn=sleep_fn,
        )
    finally:
        _close_client_safely(client)

    diagnostics = {
        "provider": "gemini",
        "model": model_name,
        "sdk": "google-genai",
        "auth_method": "x-goog-api-key",
        "thinking_level": "LOW" if _supports_thinking_level(model_name) else "N/A",
        "timeout_seconds": timeout_s,
        "attempts": meta["attempts"],
        "duration_ms": meta["duration_ms"],
        "http_status": meta["http_status"],
        "error_category": meta["error_category"],
    }
    _AI_LOGGER.info(
        "Gemini connection test finished: model=%s ok=%s category=%s http=%s attempts=%s duration_ms=%s",
        model_name,
        meta["ok"],
        meta["error_category"],
        meta["http_status"],
        meta["attempts"],
        meta["duration_ms"],
    )

    if not meta["ok"]:
        return {
            "ok": False,
            "message": meta["message"],
            "error_category": meta["error_category"],
            "http_status": meta["http_status"],
            "attempts": meta["attempts"],
            "duration_ms": meta["duration_ms"],
            "diagnostics": diagnostics,
        }

    out_text = _extract_response_text(resp) or "OK"
    return {
        "ok": True,
        "message": (
            f"Connected to Google Gemini ({model_name}) via google-genai SDK in {meta['duration_ms']} ms "
            f"(thinking=LOW, attempts={meta['attempts']}). Model replied: {out_text[:40]}"
        ),
        "error_category": "none",
        "http_status": 200,
        "attempts": meta["attempts"],
        "duration_ms": meta["duration_ms"],
        "diagnostics": diagnostics,
    }


def _generate_gemini(
    api_key: str,
    model_name: str,
    system_prompt: str,
    user_prompt: str,
    max_tokens: int,
    *,
    thinking_level: str = "MEDIUM",
    timeout_seconds: int | None = None,
    client_factory=None,
    sleep_fn=None,
) -> dict:
    timeout_s = get_configured_timeout_seconds(timeout_seconds)
    factory = client_factory or _default_gemini_client_factory
    client = factory(api_key, timeout_s, "v1beta")

    # Gemini 4 thinking models share `max_output_tokens` between hidden thought tokens and visible output.
    # Add thinking-budget headroom so reasoning never truncates the visible answer mid-sentence.
    is_thinking = _supports_thinking_level(model_name)
    base_max = int(max_tokens or 650)
    if is_thinking:
        lvl = (thinking_level or "MEDIUM").strip().upper()
        headroom = 1536 if lvl == "LOW" else 2560
        effective_max_tokens = max(base_max + headroom, 2560 if lvl == "LOW" else 4096)
    else:
        effective_max_tokens = base_max

    def _call(use_thinking: bool):
        cfg = _build_gemini_config(
            model_name,
            max_output_tokens=effective_max_tokens,
            temperature=0.35,
            system_instruction=system_prompt,
            thinking_level=thinking_level,
            use_thinking=use_thinking,
        )
        return client.models.generate_content(
            model=model_name,
            contents=user_prompt,
            config=cfg,
        )

    try:
        resp, meta = _execute_gemini_with_retry(
            _call,
            api_key=api_key,
            model_name=model_name,
            timeout_seconds=timeout_s,
            max_attempts=DEFAULT_RETRY_ATTEMPTS,
            sleep_fn=sleep_fn,
        )
    finally:
        _close_client_safely(client)

    _AI_LOGGER.info(
        "Gemini generate completed: model=%s ok=%s category=%s thinking=%s attempts=%s duration_ms=%s",
        model_name,
        meta["ok"],
        meta["error_category"],
        thinking_level,
        meta["attempts"],
        meta["duration_ms"],
    )

    if not meta["ok"]:
        return {
            "ok": False,
            "text": None,
            "error": meta["message"],
            "error_category": meta["error_category"],
            "http_status": meta["http_status"],
            "duration_ms": meta["duration_ms"],
            "attempts": meta["attempts"],
        }

    text = _extract_response_text(resp)
    if not text:
        return {
            "ok": False,
            "text": None,
            "error": "Gemini returned an empty response.",
            "error_category": "empty_response",
            "http_status": 502,
            "duration_ms": meta["duration_ms"],
            "attempts": meta["attempts"],
        }
    return {
        "ok": True,
        "text": text,
        "error": None,
        "error_category": "none",
        "http_status": 200,
        "duration_ms": meta["duration_ms"],
        "attempts": meta["attempts"],
        "thinking_level": thinking_level,
    }


def _stream_gemini(
    api_key: str,
    model_name: str,
    system_prompt: str,
    user_prompt: str,
    max_tokens: int,
    *,
    thinking_level: str = "MEDIUM",
    timeout_seconds: int | None = None,
    client_factory=None,
) -> Iterator[dict]:
    timeout_s = get_configured_timeout_seconds(timeout_seconds)
    factory = client_factory or _default_gemini_client_factory
    client = factory(api_key, timeout_s, "v1beta")
    is_thinking = _supports_thinking_level(model_name)
    base_max = int(max_tokens or 650)
    if is_thinking:
        lvl = (thinking_level or "MEDIUM").strip().upper()
        headroom = 1536 if lvl == "LOW" else 2560
        effective_max_tokens = max(base_max + headroom, 2560 if lvl == "LOW" else 4096)
    else:
        effective_max_tokens = base_max
    t_start = time.monotonic()

    try:
        use_thinking = True
        while True:
            try:
                cfg = _build_gemini_config(
                    model_name,
                    max_output_tokens=effective_max_tokens,
                    temperature=0.35,
                    system_instruction=system_prompt,
                    thinking_level=thinking_level,
                    use_thinking=use_thinking,
                )
                stream = client.models.generate_content_stream(
                    model=model_name,
                    contents=user_prompt,
                    config=cfg,
                )
                collected: list[str] = []
                for chunk in stream:
                    delta = _extract_chunk_delta(chunk)
                    if delta:
                        collected.append(delta)
                        yield {"type": "chunk", "text": delta}
                duration_ms = max(1, round((time.monotonic() - t_start) * 1000))
                yield {"type": "done", "text": "".join(collected).strip(), "duration_ms": duration_ms}
                return
            except Exception as exc:
                cat, msg, status_code, _ = _classify_gemini_exception(exc, api_key, model_name, timeout_s)
                if cat == "thinking_config_unsupported" and use_thinking:
                    use_thinking = False
                    continue
                _AI_LOGGER.warning(
                    "Gemini stream failed: model=%s category=%s http=%s duration_ms=%s",
                    model_name,
                    cat,
                    status_code,
                    round((time.monotonic() - t_start) * 1000),
                )
                yield {
                    "type": "error",
                    "error": scrub_secrets(msg, api_key),
                    "error_category": cat,
                    "http_status": status_code,
                }
                return
    finally:
        _close_client_safely(client)


# ---------------------------------------------------------------------------
# OpenRouter Adapter (Extensible Provider Architecture)
# ---------------------------------------------------------------------------
_OPENROUTER_MODEL_RE = re.compile(r"^[a-z0-9_-]+/[A-Za-z0-9._:-]+$", re.IGNORECASE)
_OPENROUTER_KEY_RE = re.compile(r"^sk-or-(?:v1-)?[A-Za-z0-9_-]{12,}$")


def _validate_openrouter_model(model_name: str) -> tuple[str | None, str | None]:
    raw = (model_name or "").strip()
    if not raw:
        return None, "OpenRouter model ID cannot be blank."
    if not _OPENROUTER_MODEL_RE.match(raw):
        return None, "OpenRouter model IDs must include a provider namespace, e.g. 'google/gemini-2.0-flash-exp:free' or 'openai/gpt-4o-mini'."
    return raw, None


def _validate_openrouter_key(api_key: str) -> str | None:
    key = api_key if api_key is not None else ""
    if not key or not key.strip():
        return "OpenRouter API key cannot be blank."
    if any(ch.isspace() or ord(ch) < 32 for ch in key):
        return "API key must not contain whitespace or line breaks."
    if key.startswith(("AIza", "AQ.")):
        return "The entered key looks like a Google Gemini key, not an OpenRouter key ('sk-or-...')."
    if not _OPENROUTER_KEY_RE.match(key):
        return "Invalid OpenRouter API key format. Expected a key starting with 'sk-or-'."
    return None


def _test_openrouter_connection(
    api_key: str,
    model_name: str,
    *,
    timeout_seconds: int | None = None,
    get_fn=None,
    post_fn=None,
    **_ignored,
) -> dict:
    timeout_s = get_configured_timeout_seconds(timeout_seconds)
    do_get = get_fn or requests.get
    do_post = post_fn or requests.post
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    t_start = time.monotonic()
    try:
        cat_resp = do_get(
            "https://openrouter.ai/api/v1/models",
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=min(timeout_s, 30),
        )
        if cat_resp.status_code in (401, 403):
            return {
                "ok": False,
                "message": "Invalid credentials (HTTP 401): OpenRouter rejected the API key.",
                "error_category": "invalid_api_key",
                "http_status": cat_resp.status_code,
                "duration_ms": max(1, round((time.monotonic() - t_start) * 1000)),
                "attempts": 1,
                "diagnostics": {"provider": "openrouter", "model": model_name, "timeout_seconds": timeout_s},
            }
        if _resp_ok(cat_resp):
            models = {m.get("id") for m in ((cat_resp.json() or {}).get("data") or []) if m.get("id")}
            if models and model_name not in models:
                return {
                    "ok": False,
                    "message": f"Unavailable model '{model_name}': Not found in the OpenRouter catalog.",
                    "error_category": "unavailable_model",
                    "http_status": 404,
                    "duration_ms": max(1, round((time.monotonic() - t_start) * 1000)),
                    "attempts": 1,
                    "diagnostics": {"provider": "openrouter", "model": model_name, "timeout_seconds": timeout_s},
                }

        gen_resp = do_post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers=headers,
            json={
                "model": model_name,
                "messages": [{"role": "user", "content": "Reply with OK"}],
                "max_tokens": 24,
                "temperature": 0,
            },
            timeout=timeout_s,
        )
        duration_ms = max(1, round((time.monotonic() - t_start) * 1000))
        if gen_resp.status_code in (401, 403):
            return {
                "ok": False,
                "message": "OpenRouter rejected the API key during completion test.",
                "error_category": "invalid_api_key",
                "http_status": gen_resp.status_code,
                "duration_ms": duration_ms,
                "attempts": 1,
                "diagnostics": {"provider": "openrouter", "model": model_name, "timeout_seconds": timeout_s},
            }
        if gen_resp.status_code == 429:
            return {
                "ok": False,
                "message": "Quota exceeded (HTTP 429) on OpenRouter.",
                "error_category": "quota_exceeded",
                "http_status": 429,
                "duration_ms": duration_ms,
                "attempts": 1,
                "diagnostics": {"provider": "openrouter", "model": model_name, "timeout_seconds": timeout_s},
            }
        if not _resp_ok(gen_resp):
            return {
                "ok": False,
                "message": _sanitize_http_error(gen_resp, api_key, f"OpenRouter test failed (HTTP {gen_resp.status_code})."),
                "error_category": "server_overload" if gen_resp.status_code >= 500 else "api_error",
                "http_status": gen_resp.status_code,
                "duration_ms": duration_ms,
                "attempts": 1,
                "diagnostics": {"provider": "openrouter", "model": model_name, "timeout_seconds": timeout_s},
            }
        return {
            "ok": True,
            "message": f"Connected to OpenRouter ({model_name}) in {duration_ms} ms.",
            "error_category": "none",
            "http_status": 200,
            "duration_ms": duration_ms,
            "attempts": 1,
            "diagnostics": {"provider": "openrouter", "model": model_name, "timeout_seconds": timeout_s, "duration_ms": duration_ms},
        }
    except requests.Timeout:
        return {
            "ok": False,
            "message": f"Timeout: OpenRouter request exceeded {timeout_s}s.",
            "error_category": "timeout",
            "http_status": None,
            "duration_ms": max(1, round((time.monotonic() - t_start) * 1000)),
            "attempts": 1,
            "diagnostics": {"provider": "openrouter", "model": model_name, "timeout_seconds": timeout_s},
        }
    except Exception as exc:
        return {
            "ok": False,
            "message": f"Network error reaching OpenRouter: {scrub_secrets(str(exc), api_key)[:160]}",
            "error_category": "network_error",
            "http_status": None,
            "duration_ms": max(1, round((time.monotonic() - t_start) * 1000)),
            "attempts": 1,
            "diagnostics": {"provider": "openrouter", "model": model_name, "timeout_seconds": timeout_s},
        }


def _generate_openrouter(
    api_key: str,
    model_name: str,
    system_prompt: str,
    user_prompt: str,
    max_tokens: int,
    *,
    timeout_seconds: int | None = None,
    post_fn=None,
    **kwargs,
) -> dict:
    timeout_s = get_configured_timeout_seconds(timeout_seconds)
    do_post = post_fn or requests.post
    t_start = time.monotonic()
    try:
        resp = do_post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": model_name,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "max_tokens": max_tokens,
                "temperature": 0.35,
            },
            timeout=timeout_s,
        )
        duration_ms = max(1, round((time.monotonic() - t_start) * 1000))
        if not _resp_ok(resp):
            return {
                "ok": False,
                "text": None,
                "error": _sanitize_http_error(resp, api_key, f"OpenRouter returned status {getattr(resp, 'status_code', 502)}."),
                "error_category": "api_error",
                "http_status": getattr(resp, "status_code", 502),
                "duration_ms": duration_ms,
                "attempts": 1,
            }
        data = resp.json() or {}
        choices = data.get("choices") or []
        msg = ((choices[0] if choices else {}).get("message") or {}).get("content") or ""
        text = str(msg).strip()
        if not text:
            return {"ok": False, "text": None, "error": "OpenRouter returned an empty response.", "error_category": "empty_response", "http_status": 502, "duration_ms": duration_ms, "attempts": 1}
        return {"ok": True, "text": text, "error": None, "error_category": "none", "http_status": 200, "duration_ms": duration_ms, "attempts": 1}
    except requests.Timeout:
        return {"ok": False, "text": None, "error": f"OpenRouter request timed out after {timeout_s}s.", "error_category": "timeout", "http_status": 504, "duration_ms": max(1, round((time.monotonic() - t_start) * 1000)), "attempts": 1}
    except Exception as exc:
        return {"ok": False, "text": None, "error": f"OpenRouter request error: {scrub_secrets(str(exc), api_key)[:180]}", "error_category": "network_error", "http_status": 502, "duration_ms": max(1, round((time.monotonic() - t_start) * 1000)), "attempts": 1}


def _stream_openrouter(
    api_key: str,
    model_name: str,
    system_prompt: str,
    user_prompt: str,
    max_tokens: int,
    *,
    timeout_seconds: int | None = None,
    post_fn=None,
    **kwargs,
) -> Iterator[dict]:
    res = _generate_openrouter(api_key, model_name, system_prompt, user_prompt, max_tokens, timeout_seconds=timeout_seconds, post_fn=post_fn)
    if not res["ok"]:
        yield {"type": "error", "error": res["error"], "error_category": res["error_category"], "http_status": res["http_status"]}
        return
    yield {"type": "chunk", "text": res["text"]}
    yield {"type": "done", "text": res["text"], "duration_ms": res["duration_ms"]}


# ---------------------------------------------------------------------------
# Provider Registry & Unified Helpers
# ---------------------------------------------------------------------------
PROVIDER_REGISTRY: dict[str, ProviderSpec] = {
    "gemini": ProviderSpec(
        id="gemini",
        label="Google Gemini",
        default_model="gemini-4-hydrogen",
        model_placeholder="gemini-4-hydrogen",
        model_hint="Enter a Gemini model ID (e.g., gemini-4-hydrogen, gemini-2.5-flash, gemini-2.0-flash).",
        key_placeholder="AQ.... or AIza...",
        key_hint="Google AI Studio key (supports newer AQ. authorization keys and legacy AIza keys). Stored encrypted and authenticated via google-genai SDK (x-goog-api-key).",
        validate_model=_validate_gemini_model,
        validate_key=_validate_gemini_key,
        test_connection=_test_gemini_connection,
        generate_text=_generate_gemini,
        stream_text=_stream_gemini,
    ),
    "openrouter": ProviderSpec(
        id="openrouter",
        label="OpenRouter (Extensible)",
        default_model="google/gemini-2.0-flash-exp:free",
        model_placeholder="google/gemini-2.0-flash-exp:free",
        model_hint="Enter a namespaced OpenRouter model ID (e.g., google/gemini-2.0-flash-exp:free, openai/gpt-4o-mini).",
        key_placeholder="sk-or-v1-...",
        key_hint="OpenRouter API key starting with sk-or-...",
        validate_model=_validate_openrouter_model,
        validate_key=_validate_openrouter_key,
        test_connection=_test_openrouter_connection,
        generate_text=_generate_openrouter,
        stream_text=_stream_openrouter,
    ),
}


def list_provider_specs() -> list[dict]:
    return [
        {
            "id": spec.id,
            "label": spec.label,
            "default_model": spec.default_model,
            "model_placeholder": spec.model_placeholder,
            "model_hint": spec.model_hint,
            "key_placeholder": spec.key_placeholder,
            "key_hint": spec.key_hint,
        }
        for spec in PROVIDER_REGISTRY.values()
    ]


def get_provider_spec(provider_id: str) -> ProviderSpec | None:
    return PROVIDER_REGISTRY.get((provider_id or "").strip().lower())


def validate_provider_model_and_key(
    provider_id: str,
    model_name: str,
    api_key: str | None = None,
    *,
    require_key: bool = False,
) -> tuple[str | None, str | None]:
    """Validate provider ID, provider-specific model ID, and (if provided) provider-specific API key."""
    spec = get_provider_spec(provider_id)
    if not spec:
        supported = ", ".join(PROVIDER_REGISTRY.keys())
        return None, f"Unsupported AI provider '{provider_id}'. Supported providers: {supported}."

    norm_model, model_err = spec.validate_model(model_name)
    if model_err:
        return None, model_err

    raw_key = api_key if api_key is not None else ""
    if require_key and not raw_key:
        return None, f"API key is required for {spec.label}."
    if api_key is not None and raw_key != "":
        key_err = spec.validate_key(raw_key)
        if key_err:
            return None, key_err

    return norm_model, None
