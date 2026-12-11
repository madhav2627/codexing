from dataclasses import dataclass


@dataclass
class ExecutionResult:
    status: str  # completed, compilation_error, runtime_error, time_limit_exceeded, memory_limit_exceeded, internal_error
    stdout: str = ""
    stderr: str = ""
    compile_output: str = ""
    time_ms: int = 0
    memory_kb: int = 0
    engine: str = "judge0"
    error_detail: str = ""
