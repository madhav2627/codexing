import ast
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from flask import current_app

from app.compiler.base import ExecutionResult

REPO_ROOT = Path(__file__).resolve().parent.parent.parent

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

_JAVA_BLOCKED_PATTERNS = [
    (re.compile(r"\bProcessBuilder\b"), "ProcessBuilder is restricted in sandbox."),
    (re.compile(r"\bRuntime\s*\.\s*getRuntime\b"), "Runtime.getRuntime() is restricted in sandbox."),
    (re.compile(r"\bSystem\s*\.\s*getenv\b"), "System.getenv() is restricted in sandbox."),
    (re.compile(r"\bSystem\s*\.\s*load(?:Library)?\s*\("), "Native library loading is restricted in sandbox."),
    (re.compile(r"\bjava\.net\."), "Networking APIs are restricted in sandbox."),
    (re.compile(r"\bjava\.nio\.file\.Files\b"), "Filesystem write APIs are restricted in sandbox."),
    (re.compile(r"\b(?:FileWriter|FileOutputStream|RandomAccessFile)\b"), "Filesystem write APIs are restricted in sandbox."),
    (re.compile(r"\bjavax\.script\."), "Script engine execution is restricted in sandbox."),
]

_JS_BLOCKED_PATTERNS = [
    (
        re.compile(r"""require\s*\(\s*['"](?:child_process|worker_threads|net|http|https|dgram|tls|os|vm|cluster)['"]\s*\)"""),
        "Restricted Node module import in sandbox.",
    ),
    (
        re.compile(r"""import\s+[\s\S]*?['"](?:child_process|fs/promises|net|http|https|os|worker_threads)['"]"""),
        "Restricted Node module import in sandbox.",
    ),
    (re.compile(r"\bprocess\s*\.\s*env\b"), "Access to process.env is restricted in sandbox."),
    (re.compile(r"\bprocess\s*\.\s*binding\b"), "Access to process.binding is restricted in sandbox."),
    (
        re.compile(r"\bfs\s*\.\s*(?:writeFile|appendFile|unlink|rm|rmdir|mkdir|rename|copyFile|chmod|chown|open|createWriteStream)\w*\s*\("),
        "Filesystem write operations are restricted in sandbox.",
    ),
]

_C_BLOCKED_PATTERNS = [
    (
        re.compile(r"#\s*include\s*<\s*(?:unistd\.h|sys/socket\.h|netdb\.h|arpa/inet\.h|dlfcn\.h)\s*>"),
        "Restricted system/network header in sandbox.",
    ),
    (
        re.compile(r"\b(?:system|popen|fork|vfork|execv|execl|execve|execvp|syscall)\s*\("),
        "Restricted process/shell call in sandbox.",
    ),
]


def _resolve_tool(tool_name: str) -> str | None:
    """Resolve compiler/runtime binary from bundled .toolchains first, then system PATH."""
    candidates = [
        REPO_ROOT / ".toolchains" / "jdk" / "bin",
        REPO_ROOT / ".toolchains" / "node" / "bin",
    ]
    exts = ("", ".exe") if os.name == "nt" else ("",)
    for folder in candidates:
        for ext in exts:
            cand = folder / f"{tool_name}{ext}"
            if cand.is_file():
                return str(cand)
    return shutil.which(tool_name)


def get_available_local_languages() -> dict[str, bool]:
    """Return availability status of each local compiler/runtime."""
    return {
        "python": bool(sys.executable),
        "java": bool(_resolve_tool("javac") and _resolve_tool("java")),
        "c": bool(_resolve_tool("gcc")),
        "cpp": bool(_resolve_tool("g++")),
        "javascript": bool(_resolve_tool("node")),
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


def _pattern_security_check(patterns: list[tuple[re.Pattern, str]], code: str) -> tuple[bool, str]:
    for pat, msg in patterns:
        if pat.search(code):
            return False, f"SecurityError: {msg}"
    return True, ""


def _detect_java_class(code: str) -> tuple[str, str]:
    """Return (source_filename_stem, main_class_name) safely for javac/java."""
    pub = re.search(r"\bpublic\s+class\s+([A-Za-z_][A-Za-z0-9_]*)", code)
    if pub:
        cls = pub.group(1)
        return cls, cls
    if re.search(r"\bclass\s+Main\b", code):
        return "Main", "Main"
    any_cls = re.search(r"\bclass\s+([A-Za-z_][A-Za-z0-9_]*)", code)
    if any_cls:
        return "Main", any_cls.group(1)
    return "Main", "Main"


def _build_safe_env(workdir: str, tool_paths: list[str]) -> dict[str, str]:
    """Build a minimal subprocess environment with zero application secrets."""
    path_dirs = []
    for tp in tool_paths:
        if tp:
            parent = str(Path(tp).parent)
            if parent not in path_dirs:
                path_dirs.append(parent)
    if os.name == "nt":
        sys_root = os.environ.get("SYSTEMROOT", r"C:\Windows")
        path_dirs.extend([f"{sys_root}\\System32", sys_root])
        env = {
            "SYSTEMROOT": sys_root,
            "PATH": os.pathsep.join(path_dirs),
            "TMPDIR": workdir,
            "TEMP": workdir,
            "TMP": workdir,
            "PYTHONIOENCODING": "utf-8",
            "PYTHONUTF8": "1",
        }
    else:
        path_dirs.extend(["/usr/local/bin", "/usr/bin", "/bin"])
        env = {
            "PATH": os.pathsep.join(path_dirs),
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
            "TMPDIR": workdir,
            "TEMP": workdir,
            "TMP": workdir,
            "PYTHONIOENCODING": "utf-8",
            "PYTHONUTF8": "1",
        }
    return env


@dataclass
class _PreparedProgram:
    language_slug: str
    workdir: str
    run_cmd: list[str]
    safe_env: dict[str, str]
    startup_cushion_s: float
    base_memory_kb: int
    error_result: ExecutionResult | None = None


class LocalSandboxExecutor:
    """
    Isolated subprocess sandbox runner supporting Python, Java, C, C++, and JavaScript
    when system/bundled toolchains are present. Never leaks app env vars or uses shell=True.
    """

    def _compile_step(
        self,
        cmd: list[str],
        workdir: str,
        safe_env: dict[str, str],
        max_chars: int,
        timeout_s: float = 20.0,
    ) -> tuple[bool, str]:
        try:
            proc = subprocess.run(
                cmd,
                input="",
                text=True,
                capture_output=True,
                timeout=timeout_s,
                cwd=workdir,
                env=safe_env,
                shell=False,
            )
        except subprocess.TimeoutExpired:
            return False, "Compilation timed out."
        except Exception as exc:
            return False, f"Compilation failed to launch: {exc}"

        if proc.returncode != 0:
            diag = (proc.stderr or proc.stdout or f"Compilation failed (exit {proc.returncode})").strip()
            return False, diag[:max_chars]
        return True, ""

    def _prepare(self, language_slug: str, code: str, workdir: str, max_chars: int) -> _PreparedProgram:
        if language_slug == "python":
            ok, err_msg = _ast_security_check(code)
            if not ok:
                status = "compilation_error" if err_msg.startswith("SyntaxError:") else "runtime_error"
                return _PreparedProgram(
                    language_slug=language_slug,
                    workdir=workdir,
                    run_cmd=[],
                    safe_env={},
                    startup_cushion_s=2.0,
                    base_memory_kb=16384,
                    error_result=ExecutionResult(
                        status=status,
                        compile_output=err_msg if status == "compilation_error" else "",
                        stderr=err_msg if status != "compilation_error" else "",
                        engine="local_sandbox",
                        error_detail=err_msg,
                    ),
                )
            script_path = Path(workdir) / "solution.py"
            script_path.write_text(code, encoding="utf-8")
            safe_env = _build_safe_env(workdir, [sys.executable])
            return _PreparedProgram(
                language_slug=language_slug,
                workdir=workdir,
                run_cmd=[sys.executable, "-I", "-B", str(script_path)],
                safe_env=safe_env,
                startup_cushion_s=2.0,
                base_memory_kb=16384,
            )

        if language_slug == "java":
            ok, err_msg = _pattern_security_check(_JAVA_BLOCKED_PATTERNS, code)
            if not ok:
                return _PreparedProgram(
                    language_slug=language_slug,
                    workdir=workdir,
                    run_cmd=[],
                    safe_env={},
                    startup_cushion_s=3.5,
                    base_memory_kb=65536,
                    error_result=ExecutionResult(
                        status="runtime_error",
                        stderr=err_msg,
                        engine="local_sandbox",
                        error_detail=err_msg,
                    ),
                )
            javac_bin = _resolve_tool("javac")
            java_bin = _resolve_tool("java")
            if not javac_bin or not java_bin:
                return _PreparedProgram(
                    language_slug=language_slug,
                    workdir=workdir,
                    run_cmd=[],
                    safe_env={},
                    startup_cushion_s=3.5,
                    base_memory_kb=65536,
                    error_result=ExecutionResult(
                        status="internal_error",
                        engine="local_sandbox",
                        error_detail=(
                            "Java JDK toolchain (javac/java) is not available on this server "
                            "and JUDGE0_API_URL is not configured."
                        ),
                    ),
                )
            file_stem, main_cls = _detect_java_class(code)
            src_path = Path(workdir) / f"{file_stem}.java"
            src_path.write_text(code, encoding="utf-8")
            safe_env = _build_safe_env(workdir, [javac_bin, java_bin])
            compiled, compile_err = self._compile_step(
                [javac_bin, "-J-Xms16m", "-J-Xmx128m", "-J-XX:+UseSerialGC", "-encoding", "UTF-8", src_path.name],
                workdir=workdir,
                safe_env=safe_env,
                max_chars=max_chars,
                timeout_s=25.0,
            )
            if not compiled:
                return _PreparedProgram(
                    language_slug=language_slug,
                    workdir=workdir,
                    run_cmd=[],
                    safe_env=safe_env,
                    startup_cushion_s=3.5,
                    base_memory_kb=65536,
                    error_result=ExecutionResult(
                        status="compilation_error",
                        compile_output=compile_err,
                        stderr=compile_err,
                        engine="local_sandbox",
                        error_detail=compile_err,
                    ),
                )
            return _PreparedProgram(
                language_slug=language_slug,
                workdir=workdir,
                run_cmd=[java_bin, "-Xms16m", "-Xmx128m", "-XX:+UseSerialGC", "-cp", workdir, main_cls],
                safe_env=safe_env,
                startup_cushion_s=3.5,
                base_memory_kb=65536,
            )

        if language_slug == "javascript":
            ok, err_msg = _pattern_security_check(_JS_BLOCKED_PATTERNS, code)
            if not ok:
                return _PreparedProgram(
                    language_slug=language_slug,
                    workdir=workdir,
                    run_cmd=[],
                    safe_env={},
                    startup_cushion_s=2.0,
                    base_memory_kb=32768,
                    error_result=ExecutionResult(
                        status="runtime_error",
                        stderr=err_msg,
                        engine="local_sandbox",
                        error_detail=err_msg,
                    ),
                )
            node_bin = _resolve_tool("node")
            if not node_bin:
                return _PreparedProgram(
                    language_slug=language_slug,
                    workdir=workdir,
                    run_cmd=[],
                    safe_env={},
                    startup_cushion_s=2.0,
                    base_memory_kb=32768,
                    error_result=ExecutionResult(
                        status="internal_error",
                        engine="local_sandbox",
                        error_detail="Node.js runtime is not installed locally and JUDGE0_API_URL is not configured.",
                    ),
                )
            script_path = Path(workdir) / "solution.js"
            script_path.write_text(code, encoding="utf-8")
            safe_env = _build_safe_env(workdir, [node_bin])
            return _PreparedProgram(
                language_slug=language_slug,
                workdir=workdir,
                run_cmd=[node_bin, "--max-old-space-size=128", str(script_path)],
                safe_env=safe_env,
                startup_cushion_s=2.0,
                base_memory_kb=32768,
            )

        if language_slug in ("c", "cpp"):
            ok, err_msg = _pattern_security_check(_C_BLOCKED_PATTERNS, code)
            if not ok:
                return _PreparedProgram(
                    language_slug=language_slug,
                    workdir=workdir,
                    run_cmd=[],
                    safe_env={},
                    startup_cushion_s=1.5,
                    base_memory_kb=16384,
                    error_result=ExecutionResult(
                        status="runtime_error",
                        stderr=err_msg,
                        engine="local_sandbox",
                        error_detail=err_msg,
                    ),
                )
            tool = "gcc" if language_slug == "c" else "g++"
            compiler_bin = _resolve_tool(tool)
            if not compiler_bin:
                return _PreparedProgram(
                    language_slug=language_slug,
                    workdir=workdir,
                    run_cmd=[],
                    safe_env={},
                    startup_cushion_s=1.5,
                    base_memory_kb=16384,
                    error_result=ExecutionResult(
                        status="internal_error",
                        engine="local_sandbox",
                        error_detail=(
                            f"Compiler '{tool}' is not installed locally and JUDGE0_API_URL is not configured."
                        ),
                    ),
                )
            ext = "c" if language_slug == "c" else "cpp"
            std_flag = "-std=c17" if language_slug == "c" else "-std=c++17"
            src_path = Path(workdir) / f"solution.{ext}"
            bin_name = "solution.exe" if os.name == "nt" else "solution"
            out_path = Path(workdir) / bin_name
            src_path.write_text(code, encoding="utf-8")
            safe_env = _build_safe_env(workdir, [compiler_bin])
            cmd = [compiler_bin, "-O2", std_flag, str(src_path), "-o", str(out_path)]
            if language_slug == "c":
                cmd.append("-lm")
            compiled, compile_err = self._compile_step(
                cmd,
                workdir=workdir,
                safe_env=safe_env,
                max_chars=max_chars,
                timeout_s=20.0,
            )
            if not compiled:
                return _PreparedProgram(
                    language_slug=language_slug,
                    workdir=workdir,
                    run_cmd=[],
                    safe_env=safe_env,
                    startup_cushion_s=1.5,
                    base_memory_kb=16384,
                    error_result=ExecutionResult(
                        status="compilation_error",
                        compile_output=compile_err,
                        stderr=compile_err,
                        engine="local_sandbox",
                        error_detail=compile_err,
                    ),
                )
            return _PreparedProgram(
                language_slug=language_slug,
                workdir=workdir,
                run_cmd=[str(out_path)],
                safe_env=safe_env,
                startup_cushion_s=1.5,
                base_memory_kb=16384,
            )

        return _PreparedProgram(
            language_slug=language_slug,
            workdir=workdir,
            run_cmd=[],
            safe_env={},
            startup_cushion_s=2.0,
            base_memory_kb=16384,
            error_result=ExecutionResult(
                status="internal_error",
                engine="local_sandbox",
                error_detail=f"Unsupported language '{language_slug}'.",
            ),
        )

    def _run_prepared(
        self,
        prepared: _PreparedProgram,
        stdin: str,
        time_limit: float,
        max_chars: int,
    ) -> ExecutionResult:
        if prepared.error_result is not None:
            return prepared.error_result

        clamped_time = max(0.5, min(float(time_limit or 2.0), 8.0))
        process_timeout = clamped_time + prepared.startup_cushion_s

        started = time.perf_counter()
        try:
            proc = subprocess.run(
                prepared.run_cmd,
                input=stdin or "",
                text=True,
                capture_output=True,
                timeout=process_timeout,
                cwd=prepared.workdir,
                env=prepared.safe_env,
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
                    memory_kb=prepared.base_memory_kb,
                    engine="local_sandbox",
                    error_detail=stderr or f"Non-zero exit code ({proc.returncode})",
                )

            return ExecutionResult(
                status="completed",
                stdout=stdout,
                stderr=stderr,
                time_ms=elapsed_ms,
                memory_kb=prepared.base_memory_kb,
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

    @contextmanager
    def batch_session(self, language_slug: str, code: str):
        """Compile/validate once and yield a fast callable for running many test cases."""
        max_chars = int(current_app.config.get("EXEC_MAX_OUTPUT_CHARS", 32768))
        with tempfile.TemporaryDirectory(prefix="cc_sandbox_") as tmpdir:
            prepared = self._prepare(language_slug, code, tmpdir, max_chars)

            def _exec(stdin: str = "", time_limit: float = 2.0) -> ExecutionResult:
                return self._run_prepared(prepared, stdin=stdin, time_limit=time_limit, max_chars=max_chars)

            yield _exec

    def execute(
        self,
        language_slug: str,
        code: str,
        stdin: str = "",
        time_limit: float = 2.0,
        memory_limit_kb: int = 131072,
    ) -> ExecutionResult:
        with self.batch_session(language_slug, code) as run_once:
            return run_once(stdin=stdin, time_limit=time_limit)
