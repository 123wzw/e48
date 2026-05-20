from abc import ABC, abstractmethod
import subprocess
import threading
from typing import Any, Dict, List, Optional


class ExecutorResult:
    def __init__(
        self,
        success: bool,
        language: str,
        protocol: str,
        return_code: int = 0,
        stdout: str = "",
        stderr: str = "",
        error_type: str = None,
        crash_stack: str = None,
        execution_time: float = 0.0,
    ):
        self.success = success
        self.language = language
        self.protocol = protocol
        self.return_code = return_code
        self.stdout = stdout
        self.stderr = stderr
        self.error_type = error_type
        self.crash_stack = crash_stack
        self.execution_time = execution_time

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "language": self.language,
            "protocol": self.protocol,
            "return_code": self.return_code,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "error_type": self.error_type,
            "crash_stack": self.crash_stack,
            "execution_time": self.execution_time,
        }


class LanguageExecutor(ABC):
    def __init__(self, timeout: float = 5.0):
        self.timeout = timeout
        self.language = self.__class__.__name__.replace("Executor", "").lower()

    @abstractmethod
    def execute(self, protocol: str, data: bytes) -> ExecutorResult:
        pass

    def _detect_error_type(self, returncode: int, stderr: str, stdout: str) -> str:
        stderr_lower = stderr.lower()
        stdout_lower = stdout.lower()
        combined = stderr_lower + stdout_lower

        if returncode == -11 or "segmentation fault" in combined or "sigsegv" in combined:
            return "SegFault"
        elif returncode == -6 or "abort" in combined or "sigabrt" in combined:
            return "Abort"
        elif returncode == -8 or "floating point exception" in combined or "sigfpe" in combined:
            return "FloatingPointError"
        elif returncode == -4 or "illegal instruction" in combined or "sigill" in combined:
            return "IllegalInstruction"
        elif returncode == -7 or "bus error" in combined or "sigbus" in combined:
            return "BusError"
        elif "stack overflow" in combined or "recursionerror" in combined or "maximum recursion depth" in combined:
            return "StackOverflow"
        elif "panic" in combined:
            return "Panic"
        elif "assertion failed" in combined or "assertionerror" in combined:
            return "AssertionFailure"
        elif "memoryerror" in combined or "out of memory" in combined or "oom" in combined:
            return "MemoryError"
        elif "timeout" in combined:
            return "Timeout"
        elif returncode != 0:
            return f"ExitCode_{returncode}"
        return None

    def _run_subprocess(
        self,
        command: List[str],
        input_data: bytes = None,
        protocol: str = None,
    ) -> ExecutorResult:
        import time

        start_time = time.time()
        try:
            process = subprocess.run(
                command,
                input=input_data,
                capture_output=True,
                timeout=self.timeout,
            )
            execution_time = time.time() - start_time

            stdout = process.stdout.decode("utf-8", errors="replace")
            stderr = process.stderr.decode("utf-8", errors="replace")

            success = process.returncode == 0
            error_type = self._detect_error_type(process.returncode, stderr, stdout)
            crash_stack = None

            if error_type:
                crash_stack = stderr if stderr else stdout
                if not crash_stack:
                    crash_stack = f"Process exited with code {process.returncode}"

            return ExecutorResult(
                success=success,
                language=self.language,
                protocol=protocol or "",
                return_code=process.returncode,
                stdout=stdout,
                stderr=stderr,
                error_type=error_type,
                crash_stack=crash_stack,
                execution_time=execution_time,
            )

        except subprocess.TimeoutExpired as e:
            execution_time = time.time() - start_time
            stderr_output = ""
            if e.stderr:
                stderr_output = e.stderr.decode("utf-8", errors="replace")
            return ExecutorResult(
                success=False,
                language=self.language,
                protocol=protocol or "",
                return_code=-1,
                stdout=e.stdout.decode("utf-8", errors="replace") if e.stdout else "",
                stderr=stderr_output or f"Timeout after {self.timeout}s",
                error_type="Timeout",
                crash_stack=f"Execution timed out after {self.timeout} seconds",
                execution_time=execution_time,
            )
        except Exception as e:
            execution_time = time.time() - start_time
            import traceback
            crash_info = traceback.format_exc()
            return ExecutorResult(
                success=False,
                language=self.language,
                protocol=protocol or "",
                return_code=-1,
                stdout="",
                stderr=str(e),
                error_type=type(e).__name__,
                crash_stack=crash_info,
                execution_time=execution_time,
            )

    def get_language(self) -> str:
        return self.language
