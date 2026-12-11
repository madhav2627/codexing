import base64
import logging
import time
from urllib.parse import urlparse

import requests
from flask import current_app

from app.compiler.base import ExecutionResult

logger = logging.getLogger(__name__)


def _b64_encode(text: str) -> str:
    return base64.b64encode((text or "").encode("utf-8")).decode("ascii")


def _b64_decode(val: str | None) -> str:
    if not val:
        return ""
    try:
        return base64.b64decode(val).decode("utf-8", errors="replace")
    except Exception:
        return str(val)


class Judge0Executor:
    """Secure backend integration with Judge0 CE (self-hosted or RapidAPI)."""

    def __init__(self):
        self.base_url = (current_app.config.get("JUDGE0_API_URL") or "").rstrip("/")
        self.api_key = current_app.config.get("JUDGE0_API_KEY") or ""
        self.auth_header = current_app.config.get("JUDGE0_AUTH_HEADER") or "X-Auth-Token"
        self.rapidapi_host = current_app.config.get("JUDGE0_RAPIDAPI_HOST") or "judge0-ce.p.rapidapi.com"
        self.timeout_seconds = int(current_app.config.get("JUDGE0_TIMEOUT_SECONDS", 15))
        self.max_output_chars = int(current_app.config.get("EXEC_MAX_OUTPUT_CHARS", 32768))

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        host = urlparse(self.base_url).netloc.lower()
        if "rapidapi.com" in host:
            if self.api_key:
                headers["x-rapidapi-key"] = self.api_key
            headers["x-rapidapi-host"] = self.rapidapi_host or host
        elif self.api_key:
            headers[self.auth_header] = self.api_key
        return headers

    def execute(
        self,
        judge0_language_id: int,
        code: str,
        stdin: str = "",
        time_limit: float = 2.0,
        memory_limit_kb: int = 131072,
    ) -> ExecutionResult:
        if not self.base_url:
            return ExecutionResult(
                status="internal_error",
                engine="judge0",
                error_detail="Judge0 API URL is not configured.",
            )

        clamped_time = max(0.5, min(float(time_limit or 2.0), 10.0))
        clamped_mem = max(32768, min(int(memory_limit_kb or 131072), 262144))

        payload = {
            "language_id": int(judge0_language_id),
            "source_code": _b64_encode(code),
            "stdin": _b64_encode(stdin),
            "cpu_time_limit": clamped_time,
            "wall_time_limit": round(clamped_time * 2.5, 2),
            "memory_limit": clamped_mem,
            "max_file_size": 1024,
        }

        try:
            create_resp = requests.post(
                f"{self.base_url}/submissions?base64_encoded=true&wait=false",
                json=payload,
                headers=self._headers(),
                timeout=10,
            )
            if create_resp.status_code >= 400:
                logger.warning("Judge0 submit error %s: %s", create_resp.status_code, create_resp.text[:300])
                return ExecutionResult(
                    status="internal_error",
                    engine="judge0",
                    error_detail=f"Compiler service returned HTTP {create_resp.status_code}.",
                )

            token = (create_resp.json() or {}).get("token")
            if not token:
                return ExecutionResult(
                    status="internal_error",
                    engine="judge0",
                    error_detail="Compiler service did not return a submission token.",
                )

            deadline = time.monotonic() + self.timeout_seconds
            interval = 0.25
            result_data = None

            while time.monotonic() < deadline:
                poll_resp = requests.get(
                    f"{self.base_url}/submissions/{token}?base64_encoded=true",
                    headers=self._headers(),
                    timeout=10,
                )
                if poll_resp.status_code >= 400:
                    return ExecutionResult(
                        status="internal_error",
                        engine="judge0",
                        error_detail=f"Compiler polling failed (HTTP {poll_resp.status_code}).",
                    )
                data = poll_resp.json() or {}
                status_id = (data.get("status") or {}).get("id", 0)
                if status_id not in (1, 2):  # 1: In Queue, 2: Processing
                    result_data = data
                    break
                time.sleep(interval)
                interval = min(interval * 1.4, 1.0)

            if result_data is None:
                return ExecutionResult(
                    status="time_limit_exceeded",
                    engine="judge0",
                    error_detail="Execution polling timed out waiting for compiler queue.",
                )

            status_obj = result_data.get("status") or {}
            status_id = status_obj.get("id", 13)
            status_desc = status_obj.get("description", "Unknown")

            stdout = _b64_decode(result_data.get("stdout"))[: self.max_output_chars]
            stderr = _b64_decode(result_data.get("stderr"))[: self.max_output_chars]
            compile_out = _b64_decode(result_data.get("compile_output"))[: self.max_output_chars]
            message = _b64_decode(result_data.get("message"))[: self.max_output_chars]

            raw_time = result_data.get("time")
            time_ms = int(float(raw_time) * 1000) if raw_time is not None else 0
            memory_kb = int(result_data.get("memory") or 0)

            if status_id == 3:
                mapped_status = "completed"
            elif status_id == 5:
                mapped_status = "time_limit_exceeded"
            elif status_id == 6:
                mapped_status = "compilation_error"
            elif status_id == 13:
                mapped_status = "internal_error"
            elif 7 <= status_id <= 12 or status_id == 14:
                if "memory" in (stderr + message).lower():
                    mapped_status = "memory_limit_exceeded"
                else:
                    mapped_status = "runtime_error"
            else:
                mapped_status = "runtime_error"

            detail = compile_out or stderr or message or status_desc
            return ExecutionResult(
                status=mapped_status,
                stdout=stdout,
                stderr=stderr or message,
                compile_output=compile_out,
                time_ms=time_ms,
                memory_kb=memory_kb,
                engine="judge0",
                error_detail=detail if mapped_status != "completed" else "",
            )

        except requests.RequestException as exc:
            logger.exception("Judge0 request failed: %s", exc)
            return ExecutionResult(
                status="internal_error",
                engine="judge0",
                error_detail="Could not reach Judge0 compiler service.",
            )

    def health_check(self) -> dict:
        if not self.base_url:
            return {"configured": False, "reachable": False, "message": "JUDGE0_API_URL is not set."}
        try:
            resp = requests.get(f"{self.base_url}/languages", headers=self._headers(), timeout=5)
            return {
                "configured": True,
                "reachable": resp.status_code < 400,
                "status_code": resp.status_code,
                "message": "Judge0 CE reachable." if resp.status_code < 400 else f"HTTP {resp.status_code}",
            }
        except requests.RequestException as exc:
            return {"configured": True, "reachable": False, "message": str(exc)}
