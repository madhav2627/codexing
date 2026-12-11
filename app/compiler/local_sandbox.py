import ast
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from flask import current_app

from app.compiler.base import ExecutionResult

# Blocked imports and builtins in offline dev local sandbox mode
_BLOCKED_MODULES = {
    "os",
    "subprocess",
    "sys",
    "socket",
    "http",
    "urllib",
    "requests",
    "shutil",
    "pathlib",
    "ctypes",
    "importlib",
    "multiprocessing",
    "threading",
    "pty",
    "fcntl",
    "resource",
    "signal",
    "pickle",
    "marshal",
    "builtins",
    "tempfile",
    "glob",
    "inspect",
    "gc",
    "code",
    "codeop",
    "webbrowser",
    "ftplib",
    "smtplib",
    "ssl",
    "sqlite3",
}

_BLOCKED_CALLS = {
    "__import__",
    "eval",
    "exec",
    "compile",
    "open",
    "breakpoint",
    "globals",
    "locals",
    "vars",
    "dir",
    "getattr",
    "setattr",
    "delattr",
}


def _ast_security_check(code: str) -> tuple[bool, str]:
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        line_info = f"Line {exc.lineno}: " if exc.lineno else ""
        return False, f"SyntaxError: {line_info}{exc.msg}"

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root_mod = alias.name.split(".")[0]
                if root_mod in _BLOCKED_MODULES:
                    return False, f"SecurityError: Import of module '{root_mod}' is restricted in local sandbox."
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                root_mod = node.module.split(".")[0]
                if root_mod in _BLOCKED_MODULES:
                    return False, f"SecurityError: Import from module '{root_mod}' is restricted in local sandbox."
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in _BLOCKED_CALLS:
                return False, f"SecurityError: Call to '{node.func.id}()' is restricted in local sandbox."
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("__") and node.attr.endswith("__") and node.attr not in ("__name__", "__main__"):
                return False, f"SecurityError: Dunder attribute access '{node.attr}' is restricted."
    return True, ""


class LocalSandboxExecutor:
    """
    Isolated subprocess Python runner for local offline development/testing ONLY
    when Judge0 CE is not configured. Never uses Python exec() or shell=True.
    """

    def execute(
        self,
        language_slug: str,
        code: str,
        stdin: str = "",
        time_limit: float = 2.0,
        memory_limit_kb: int = 131072,
    ) -> ExecutionResult:
        max_chars = int(current_app.config.get("EXEC_MAX_OUTPUT_CHARS", 32768))

        if language_slug != "python":
            return ExecutionResult(
                status="internal_error",
                engine="local_sandbox",
                error_detail=(
                    f"Language '{language_slug}' requires Judge0 CE execution backend. "
                    "Configure JUDGE0_API_URL in .env to run C, C++, Java, or JavaScript."
                ),
            )

        ok, err_msg = _ast_security_check(code)
        if not ok:
            status = "compilation_error" if err_msg.startswith("SyntaxError:") else "runtime_error"
            return ExecutionResult(
                status=status,
                compile_output=err_msg if status == "compilation_error" else "",
                stderr=err_msg if status != "compilation_error" else "",
                engine="local_sandbox",
                error_detail=err_msg,
            )

        clamped_time = max(0.5, min(float(time_limit or 2.0), 8.0))
        # Allow a brief process-spawn cushion in local sandbox so interpreter startup jitter never false-triggers TLE.
        process_timeout = clamped_time + 2.0
        safe_env = {
            "PYTHONIOENCODING": "utf-8",
            "PYTHONUTF8": "1",
        }

        with tempfile.TemporaryDirectory(prefix="cc_sandbox_") as tmpdir:
            script_path = Path(tmpdir) / "solution.py"
            script_path.write_text(code, encoding="utf-8")

            started = time.perf_counter()
            try:
                proc = subprocess.run(
                    [sys.executable, "-I", "-B", str(script_path)],
                    input=stdin or "",
                    text=True,
                    capture_output=True,
                    timeout=process_timeout,
                    cwd=tmpdir,
                    env=safe_env,
                    shell=False,
                )
                elapsed_ms = max(1, int((time.perf_counter() - started) * 1000))
                stdout = (proc.stdout or "")[:max_chars]
                stderr = (proc.stderr or "")[:max_chars]

                if proc.returncode != 0:
                    return ExecutionResult(
                        status="runtime_error",
                        stdout=stdout,
                        stderr=stderr or f"Exited with status code {proc.returncode}",
                        time_ms=elapsed_ms,
                        memory_kb=16384,
                        engine="local_sandbox",
                        error_detail=stderr or f"Non-zero exit code ({proc.returncode})",
                    )

                return ExecutionResult(
                    status="completed",
                    stdout=stdout,
                    stderr=stderr,
                    time_ms=elapsed_ms,
                    memory_kb=16384,
                    engine="local_sandbox",
                )
            except subprocess.TimeoutExpired:
                elapsed_ms = int(clamped_time * 1000)
                return ExecutionResult(
                    status="time_limit_exceeded",
                    time_ms=elapsed_ms,
                    engine="local_sandbox",
                    error_detail=f"Time Limit Exceeded ({clamped_time:.1f}s).",
                )
            except Exception as exc:
                return ExecutionResult(
                    status="internal_error",
                    engine="local_sandbox",
                    error_detail=f"Local sandbox execution failed: {exc}",
                )
