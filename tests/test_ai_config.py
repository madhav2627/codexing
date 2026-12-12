import logging
from types import SimpleNamespace

from google.genai import errors as genai_errors, types as genai_types
import httpx2
import pytest

from app.extensions import db
from app.models.aptitude import AdminAuditLog, AptitudeAIConfig, AptitudeQuestion, AptitudeTopic
from app.services.ai_crypto import CredentialEncryptionError, decrypt_api_key
from tests.conftest import api_delete, api_post, api_put, get_csrf, login_user, register_and_onboard_student


def _install_fake_gemini_sdk(monkeypatch, *, custom_handler=None):
    """Patch google.genai.Client cleanly to capture SDK calls, headers, thinking_level, and timeout_ms."""
    calls = []

    class FakeModels:
        def __init__(self, api_key, http_options):
            self.api_key = api_key
            self.http_options = http_options

        def generate_content(self, *, model, contents, config=None, **kwargs):
            entry = {
                "method": "generate_content",
                "api_key": self.api_key,
                "timeout_ms": getattr(self.http_options, "timeout", None),
                "api_version": getattr(self.http_options, "api_version", None),
                "model": model,
                "contents": contents,
                "config": config,
            }
            calls.append(entry)
            if custom_handler:
                return custom_handler(entry)
            return SimpleNamespace(text=f"Gemini SDK reply from {model}", candidates=[])

        def generate_content_stream(self, *, model, contents, config=None, **kwargs):
            entry = {
                "method": "generate_content_stream",
                "api_key": self.api_key,
                "timeout_ms": getattr(self.http_options, "timeout", None),
                "api_version": getattr(self.http_options, "api_version", None),
                "model": model,
                "contents": contents,
                "config": config,
            }
            calls.append(entry)
            if custom_handler:
                return custom_handler(entry)
            return iter([
                SimpleNamespace(text="Hello ", candidates=[]),
                SimpleNamespace(text="from stream!", candidates=[]),
            ])

    class FakeClient:
        def __init__(self, *, api_key=None, http_options=None, **kwargs):
            self.api_key = api_key
            self.http_options = http_options
            self.models = FakeModels(api_key, http_options)

        def close(self):
            pass

    monkeypatch.setattr("app.services.ai_providers.genai.Client", FakeClient)
    monkeypatch.setattr("app.services.ai_providers.time.sleep", lambda _s: None)
    return calls


def test_ai_config_access_control(client):
    """Unauthenticated and student users must never access or mutate Admin AI Settings."""
    anon_csrf = get_csrf(client)
    for method, url in [
        ("GET", "/api/admin/aptitude/ai-settings"),
        ("PUT", "/api/admin/aptitude/ai-settings"),
        ("POST", "/api/admin/aptitude/ai-settings/test"),
        ("DELETE", "/api/admin/aptitude/ai-settings"),
        ("GET", "/admin/aptitude/ai-settings"),
    ]:
        resp = client.open(url, method=method, headers={"X-CSRF-Token": anon_csrf})
        assert resp.status_code in (302, 401), f"{method} {url} should block unauthenticated"

    register_and_onboard_student(client, name="No Admin", email="student_noadmin@example.com")
    assert client.get("/api/admin/aptitude/ai-settings").status_code == 403
    assert api_put(client, "/api/admin/aptitude/ai-settings", {"enabled": True}).status_code == 403
    assert api_post(client, "/api/admin/aptitude/ai-settings/test", {}).status_code == 403
    assert api_delete(client, "/api/admin/aptitude/ai-settings").status_code == 403


def test_master_key_required_and_aes_gcm_storage(app, client, caplog):
    """Refuse plaintext/unconfigured master key storage, encrypt via AES-256-GCM, and never leak keys."""
    caplog.set_level(logging.DEBUG)
    login_user(client, "host@codexing.local", "ChangeMeHost123!")

    raw_gemini_key = "AQ.DemoSecretKey1234567890abcdef.Part2"
    orig_master = app.config["AI_ENCRYPTION_KEY"]

    # 1. Missing master key must refuse saving credentials
    app.config["AI_ENCRYPTION_KEY"] = ""
    no_mk = api_put(
        client,
        "/api/admin/aptitude/ai-settings",
        {"provider": "gemini", "model": "gemini-4-hydrogen", "api_key": raw_gemini_key, "enabled": True},
    )
    assert no_mk.status_code == 400
    assert "AI_ENCRYPTION_KEY" in no_mk.get_json()["error"]
    with app.app_context():
        cfg = AptitudeAIConfig.query.first()
        assert cfg is None or not cfg.encrypted_api_key

    # 2. Restoring master key allows encrypted storage, but refuses master == api_key
    app.config["AI_ENCRYPTION_KEY"] = orig_master
    same_key = api_put(
        client,
        "/api/admin/aptitude/ai-settings",
        {"provider": "gemini", "model": "gemini-4-hydrogen", "api_key": orig_master, "enabled": True},
    )
    assert same_key.status_code == 400

    # 3. Valid encrypted save succeeds without leaking raw key anywhere
    saved = api_put(
        client,
        "/api/admin/aptitude/ai-settings",
        {"provider": "gemini", "model": "gemini-4-hydrogen", "api_key": raw_gemini_key, "enabled": True},
    )
    assert saved.status_code == 200
    saved_text = saved.get_data(as_text=True)
    assert raw_gemini_key not in saved_text
    assert orig_master not in saved_text
    assert saved.get_json()["settings"]["api_key_configured"] is True
    assert saved.get_json()["settings"]["http_timeout_seconds"] == 120
    assert saved.get_json()["settings"]["frontend_timeout_ms"] >= 135000

    get_resp = client.get("/api/admin/aptitude/ai-settings")
    assert get_resp.status_code == 200
    assert raw_gemini_key not in get_resp.get_data(as_text=True)

    with app.app_context():
        row = AptitudeAIConfig.query.filter_by(config_slot="default").first()
        assert row is not None
        assert row.encrypted_api_key and row.encryption_iv
        assert row.encryption_version == "aes-256-gcm-v1"
        assert raw_gemini_key not in row.encrypted_api_key
        assert "DemoSecretKey" not in row.masked_key_label
        assert decrypt_api_key(row.encrypted_api_key, row.encryption_iv, "gemini", row.encryption_version) == raw_gemini_key

        tampered = "X" + row.encrypted_api_key[1:]
        with pytest.raises(CredentialEncryptionError):
            decrypt_api_key(tampered, row.encryption_iv, "gemini", row.encryption_version)

        logs = AdminAuditLog.query.all()
        for l in logs:
            assert raw_gemini_key not in str(l.summary)
            assert raw_gemini_key not in str(l.details_json)

    assert raw_gemini_key not in caplog.text
    assert orig_master not in caplog.text


def test_provider_model_and_key_cross_validation(client):
    """Provider-specific model IDs and API keys must not be interchangeable across providers."""
    login_user(client, "host@codexing.local", "ChangeMeHost123!")

    bad_m = api_put(
        client,
        "/api/admin/aptitude/ai-settings",
        {"provider": "gemini", "model": "google/gemini-2.0-flash", "api_key": "AQ.ValidKeyFormat1234567890abcd"},
    )
    assert bad_m.status_code == 400
    bad_k = api_put(
        client,
        "/api/admin/aptitude/ai-settings",
        {"provider": "gemini", "model": "gemini-4-hydrogen", "api_key": "sk-or-v1-wrongprovider123456"},
    )
    assert bad_k.status_code == 400

    bad_or_m = api_put(
        client,
        "/api/admin/aptitude/ai-settings",
        {"provider": "openrouter", "model": "gemini-2.0-flash", "api_key": "sk-or-v1-validopenrouter123456"},
    )
    assert bad_or_m.status_code == 400
    for gk in ("AIzaSyWrongKeyForOpenRouter123456", "AQ.Ab8RN6WrongKeyForOpenRouter123456"):
        bad_or_k = api_put(
            client,
            "/api/admin/aptitude/ai-settings",
            {"provider": "openrouter", "model": "openai/gpt-4o-mini", "api_key": gk},
        )
        assert bad_or_k.status_code == 400


def test_sdk_timeout_low_thinking_retries_and_error_categories(app, client, monkeypatch):
    """Verify google-genai SDK config (120s=120000ms timeout, LOW thinking, 'Reply with OK'), retries, and non-retry fast fails."""
    attempt_log = []

    def handler(entry):
        attempt_log.append(entry)
        key = entry["api_key"]
        if "RetryThenPass" in key:
            if len([c for c in attempt_log if "RetryThenPass" in c["api_key"]]) < 3:
                raise genai_errors.APIError(
                    503,
                    {"error": {"code": 503, "status": "UNAVAILABLE", "message": "Model overloaded"}},
                )
            return SimpleNamespace(text="OK", candidates=[])
        if "AlwaysTimeout" in key:
            raise httpx2.ReadTimeout("timed out reading from generativelanguage.googleapis.com")
        if "BadKey400" in key:
            raise genai_errors.APIError(
                400,
                {
                    "error": {
                        "code": 400,
                        "status": "INVALID_ARGUMENT",
                        "message": f"API key not valid for {key}",
                        "details": [{"reason": "API_KEY_INVALID"}],
                    }
                },
            )
        if "PermDenied403" in key:
            raise genai_errors.APIError(
                403,
                {"error": {"code": 403, "status": "PERMISSION_DENIED", "message": "Permission denied for project"}},
            )
        if "Quota429" in key:
            raise genai_errors.APIError(
                429,
                {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": "Quota limit reached"}},
            )
        if entry["model"] == "gemini-missing-404":
            raise genai_errors.APIError(
                404,
                {"error": {"code": 404, "status": "NOT_FOUND", "message": "Model not found"}},
            )
        return SimpleNamespace(text="OK", candidates=[])

    sdk_calls = _install_fake_gemini_sdk(monkeypatch, custom_handler=handler)
    login_user(client, "host@codexing.local", "ChangeMeHost123!")

    # Save valid working AQ. config for gemini-4-hydrogen
    aq_key = "AQ.Ab8RN6PrimaryHydrogenKey_Alpha.Beta_1234567890_PreserveExactly"
    r_save = api_put(
        client,
        "/api/admin/aptitude/ai-settings",
        {"provider": "gemini", "model": "gemini-4-hydrogen", "api_key": aq_key, "enabled": True},
    )
    assert r_save.status_code == 200

    # Test Connection: must send exact minimal "Reply with OK", 120000ms timeout, ThinkingLevel.LOW
    t_ok = api_post(client, "/api/admin/aptitude/ai-settings/test", {"provider": "gemini", "model": "gemini-4-hydrogen"})
    assert t_ok.status_code == 200
    t_json = t_ok.get_json()
    assert t_json["ok"] is True
    assert t_json["error_category"] == "none"
    assert t_json["attempts"] == 1
    assert t_json["duration_ms"] >= 1
    assert t_json["diagnostics"]["thinking_level"] == "LOW"
    assert t_json["diagnostics"]["timeout_seconds"] == 120

    probe_call = sdk_calls[-1]
    assert probe_call["model"] == "gemini-4-hydrogen"
    assert probe_call["contents"] == "Reply with OK"
    assert probe_call["timeout_ms"] == 120000
    assert probe_call["api_key"] == aq_key
    assert probe_call["config"].thinking_config.thinking_level == genai_types.ThinkingLevel.LOW

    # Transient 503 overload MUST retry with backoff and succeed on attempt 3
    t_retry = api_post(
        client,
        "/api/admin/aptitude/ai-settings/test",
        {"provider": "gemini", "model": "gemini-4-hydrogen", "api_key": "AQ.RetryThenPass1234567890"},
    )
    assert t_retry.status_code == 200
    assert t_retry.get_json()["ok"] is True
    assert t_retry.get_json()["attempts"] == 3

    # Timeout retries bounded to 3 attempts and returns explicit error_category='timeout'
    attempt_log.clear()
    t_to = api_post(
        client,
        "/api/admin/aptitude/ai-settings/test",
        {"provider": "gemini", "model": "gemini-4-hydrogen", "api_key": "AQ.AlwaysTimeout1234567890"},
    )
    assert t_to.status_code == 200
    assert t_to.get_json()["ok"] is False
    assert t_to.get_json()["error_category"] == "timeout"
    assert t_to.get_json()["attempts"] == 3

    # Non-retried errors (400 bad key, 403 perm, 404 bad model) MUST stop on attempt 1!
    for key_input, mod_input, expected_cat in [
        ("AQ.BadKey400_SecretToken_ShouldRedact", "gemini-4-hydrogen", "invalid_api_key"),
        ("AQ.PermDenied403_123456", "gemini-4-hydrogen", "permission_denied"),
        ("AQ.ValidKeyForModel404_123", "gemini-missing-404", "unavailable_model"),
    ]:
        resp = api_post(
            client,
            "/api/admin/aptitude/ai-settings/test",
            {"provider": "gemini", "model": mod_input, "api_key": key_input},
        )
        data = resp.get_json()
        assert data["ok"] is False
        assert data["error_category"] == expected_cat
        assert data["attempts"] == 1, f"{expected_cat} must NOT retry unnecessarily"
        assert key_input not in resp.get_data(as_text=True)

    # Working AQ. config must remain 100% preserved after all failed preview tests
    with app.app_context():
        still_good = AptitudeAIConfig.query.filter_by(config_slot="default").first()
        assert still_good.enabled is True
        assert still_good.model_name == "gemini-4-hydrogen"
        assert still_good.last_test_status == "success"
        assert decrypt_api_key(still_good.encrypted_api_key, still_good.encryption_iv, "gemini", still_good.encryption_version) == aq_key


def test_runtime_switching_streaming_openrouter_and_removal(app, client, monkeypatch):
    """Verify student synchronous + SSE streaming AI tutor, dynamic model/key switching, OpenRouter, and config removal."""
    sdk_calls = _install_fake_gemini_sdk(monkeypatch)

    def fake_or_get(url, headers=None, timeout=10, **kwargs):
        return SimpleNamespace(status_code=200, ok=True, json=lambda: {"data": [{"id": "google/gemini-2.0-flash-exp:free"}]})

    def fake_or_post(url, headers=None, json=None, timeout=15, **kwargs):
        return SimpleNamespace(
            status_code=200,
            ok=True,
            json=lambda: {"choices": [{"message": {"content": "OpenRouter live reply."}}]},
        )

    monkeypatch.setattr("app.services.ai_providers.requests.get", fake_or_get)
    monkeypatch.setattr("app.services.ai_providers.requests.post", fake_or_post)

    register_and_onboard_student(client, name="Stream Student", email="stream_stu@example.com")
    with app.app_context():
        top = AptitudeTopic.query.first()
        q = AptitudeQuestion.query.filter_by(topic_id=top.id, question_type="mcq").first()
        tslug = top.slug
        qid = q.id
        cidx = q.correct_option_index

    api_post(client, "/api/auth/logout", {})
    login_user(client, "host@codexing.local", "ChangeMeHost123!")

    key1 = "AQ.WorkingKeyOne_1234567890_AbCdEf"
    assert api_put(
        client,
        "/api/admin/aptitude/ai-settings",
        {"provider": "gemini", "model": "gemini-4-hydrogen", "api_key": key1, "enabled": True},
    ).status_code == 200

    api_post(client, "/api/auth/logout", {})
    login_user(client, "stream_stu@example.com", "Password123")

    # Student overrides blocked (400)
    assert api_post(
        client,
        "/api/aptitude/ai/ask",
        {"mode": "concept", "topic_slug": tslug, "provider": "gemini", "model": "gemini-2.5-pro", "api_key": "AQ.SpoofKey123456"},
    ).status_code == 400

    # Student concept/hint modes (LOW for snappy interactive chat) & post-attempt explain mode (MEDIUM reasoning)
    st_concept = api_post(client, "/api/aptitude/ai/ask", {"mode": "concept", "topic_slug": tslug})
    assert st_concept.status_code == 200
    assert st_concept.get_json()["thinking_level"] == "LOW"
    assert key1 not in st_concept.get_data(as_text=True)

    st_similar = api_post(client, "/api/aptitude/ai/ask", {"mode": "similar", "topic_slug": tslug, "question_id": qid})
    assert st_similar.status_code == 200
    assert st_similar.get_json()["thinking_level"] == "MEDIUM"

    st_hint = api_post(client, "/api/aptitude/ai/ask", {"mode": "hint", "topic_slug": tslug, "question_id": qid})
    assert st_hint.status_code == 200
    assert st_hint.get_json()["thinking_level"] == "LOW"

    # Student SSE streaming endpoint works cleanly without exposing key
    csrf = get_csrf(client)
    st_stream = client.post(
        "/api/aptitude/ai/stream",
        json={"mode": "concept", "topic_slug": tslug},
        headers={"X-CSRF-Token": csrf},
    )
    assert st_stream.status_code == 200
    assert "text/event-stream" in st_stream.content_type
    sse_body = st_stream.get_data(as_text=True)
    assert "event: chunk" in sse_body
    assert "Hello " in sse_body and "from stream!" in sse_body
    assert "event: done" in sse_body
    assert key1 not in sse_body

    # Admin rotates key to legacy AIza & switches model -> takes effect immediately
    api_post(client, "/api/auth/logout", {})
    login_user(client, "host@codexing.local", "ChangeMeHost123!")
    key2 = "AIzaSyRotatedLegacyKey0987654321xyz"
    assert api_put(
        client,
        "/api/admin/aptitude/ai-settings",
        {"provider": "gemini", "model": "gemini-2.5-flash", "api_key": key2, "enabled": True},
    ).status_code == 200

    api_post(client, "/api/auth/logout", {})
    login_user(client, "stream_stu@example.com", "Password123")
    st_rotated = api_post(client, "/api/aptitude/ai/ask", {"mode": "concept", "topic_slug": tslug})
    assert st_rotated.status_code == 200
    assert st_rotated.get_json()["model"] == "gemini-2.5-flash"
    assert sdk_calls[-1]["api_key"] == key2

    # Switch to OpenRouter cleanly
    api_post(client, "/api/auth/logout", {})
    login_user(client, "host@codexing.local", "ChangeMeHost123!")
    or_key = "sk-or-v1-validopenrouterkey12345678"
    assert api_put(
        client,
        "/api/admin/aptitude/ai-settings",
        {"provider": "openrouter", "model": "google/gemini-2.0-flash-exp:free", "api_key": or_key, "enabled": True},
    ).status_code == 200
    assert api_post(client, "/api/admin/aptitude/ai-settings/test", {}).get_json()["ok"] is True

    api_post(client, "/api/auth/logout", {})
    login_user(client, "stream_stu@example.com", "Password123")
    st_or = api_post(client, "/api/aptitude/ai/ask", {"mode": "concept", "topic_slug": tslug})
    assert st_or.status_code == 200
    assert st_or.get_json()["provider"] == "openrouter"
    assert or_key not in st_or.get_data(as_text=True)

    # Remove configuration clears encrypted key & disables AI while normal Aptitude Arena stays active
    app.config["GEMINI_API_KEY"] = "AIzaSyStaleEnvFallbackKey1234567890"
    api_post(client, "/api/auth/logout", {})
    login_user(client, "host@codexing.local", "ChangeMeHost123!")
    r_del = api_delete(client, "/api/admin/aptitude/ai-settings")
    assert r_del.status_code == 200
    assert r_del.get_json()["settings"]["enabled"] is False
    assert r_del.get_json()["settings"]["credentials_removed"] is True

    api_post(client, "/api/auth/logout", {})
    login_user(client, "stream_stu@example.com", "Password123")
    assert api_post(client, "/api/aptitude/ai/ask", {"mode": "concept", "topic_slug": tslug}).status_code == 503
    assert api_post(client, "/api/aptitude/ai/stream", {"mode": "concept", "topic_slug": tslug}).status_code == 503

    att = api_post(client, f"/api/aptitude/questions/{qid}/attempt", {"selected_option_index": cidx})
    assert att.status_code == 200 and att.get_json()["is_correct"] is True
