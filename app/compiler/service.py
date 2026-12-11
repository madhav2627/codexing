from flask import current_app

from app.compiler.base import ExecutionResult
from app.compiler.judge0 import Judge0Executor
from app.compiler.local_sandbox import LocalSandboxExecutor


def get_active_compiler_mode() -> str:
    provider = (current_app.config.get("COMPILER_PROVIDER") or "auto").strip().lower()
    judge0_url = (current_app.config.get("JUDGE0_API_URL") or "").strip()

    if provider == "judge0":
        return "judge0"
    if provider == "local_sandbox":
        return "local_sandbox"

    # auto mode
    if judge0_url:
        return "judge0"
    if current_app.config.get("FLASK_ENV") != "production" or current_app.config.get("TESTING"):
        return "local_sandbox"
    return "judge0"


def normalize_output(text: str) -> str:
    if text is None:
        return ""
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines)


def compare_outputs(actual: str, expected: str) -> bool:
    return normalize_output(actual) == normalize_output(expected)


def run_code(language, code: str, stdin: str = "", time_limit: float = 2.0, memory_limit_kb: int = 131072) -> ExecutionResult:
    mode = get_active_compiler_mode()
    if mode == "judge0":
        return Judge0Executor().execute(
            judge0_language_id=language.judge0_id,
            code=code,
            stdin=stdin,
            time_limit=time_limit,
            memory_limit_kb=memory_limit_kb,
        )
    return LocalSandboxExecutor().execute(
        language_slug=language.slug,
        code=code,
        stdin=stdin,
        time_limit=time_limit,
        memory_limit_kb=memory_limit_kb,
    )


def evaluate_submission(language, code: str, public_cases: list, hidden_cases: list, default_time_limit: float = 2.0, default_memory_kb: int = 131072) -> dict:
    """
    Executes code against public and hidden test cases cleanly.
    Never includes hidden test inputs or expected outputs in returned payload.
    """
    results = []
    passed_count = 0
    total_count = len(public_cases) + len(hidden_cases)
    max_time_ms = 0
    max_memory_kb = 0
    overall_status = "accepted"
    error_message = ""
    engine = get_active_compiler_mode()

    def _run_cases_with(exec_fn):
        nonlocal passed_count, max_time_ms, max_memory_kb, overall_status, error_message, engine

        def _run_case(tc, case_type: str, idx: int):
            nonlocal passed_count, max_time_ms, max_memory_kb, overall_status, error_message, engine
            tl = tc.time_limit or default_time_limit
            ml = tc.memory_limit_kb or default_memory_kb
            res = exec_fn(tc.input_data or "", tl, ml)
            engine = res.engine
            max_time_ms = max(max_time_ms, res.time_ms)
            max_memory_kb = max(max_memory_kb, res.memory_kb)

            if res.status == "completed":
                matched = compare_outputs(res.stdout, tc.expected_output)
                if matched:
                    passed_count += 1
                    case_status = "passed"
                else:
                    case_status = "wrong_answer"
                    if overall_status == "accepted":
                        overall_status = "wrong_answer"
                        error_message = (
                            f"Wrong Answer on {'Sample' if case_type == 'public' else 'Hidden'} Test Case #{idx}."
                        )
            else:
                case_status = res.status
                if overall_status == "accepted":
                    overall_status = res.status
                    error_message = res.error_detail or res.stderr or res.compile_output or res.status

            if case_type == "public":
                results.append(
                    {
                        "case_type": "public",
                        "index": idx,
                        "passed": case_status == "passed",
                        "status": case_status,
                        "input_data": tc.input_data,
                        "expected_output": tc.expected_output,
                        "actual_output": res.stdout,
                        "stderr": res.stderr or res.compile_output,
                        "time_ms": res.time_ms,
                    }
                )
            else:
                # Strict protection: never expose hidden test case input, expected output, or stdout!
                results.append(
                    {
                        "case_type": "hidden",
                        "index": idx,
                        "passed": case_status == "passed",
                        "status": case_status,
                        "time_ms": res.time_ms,
                    }
                )
            return res.status in ("compilation_error", "internal_error")

        for idx, tc in enumerate(public_cases, start=1):
            if _run_case(tc, "public", idx):
                break

        if overall_status not in ("compilation_error", "internal_error"):
            for idx, tc in enumerate(hidden_cases, start=1):
                if _run_case(tc, "hidden", idx):
                    break

    if engine == "local_sandbox":
        with LocalSandboxExecutor().batch_session(language.slug, code) as batch_run:
            _run_cases_with(lambda inp, tl, _ml: batch_run(stdin=inp, time_limit=tl))
    else:
        _run_cases_with(lambda inp, tl, ml: run_code(language, code, inp, time_limit=tl, memory_limit_kb=ml))

    if total_count == 0:
        overall_status = "internal_error"
        error_message = "This problem has no configured test cases."

    return {
        "status": overall_status,
        "passed_test_cases": passed_count,
        "total_test_cases": total_count,
        "execution_time_ms": max_time_ms,
        "memory_kb": max_memory_kb,
        "error_message": error_message,
        "test_results": results,
        "execution_engine": engine,
    }
