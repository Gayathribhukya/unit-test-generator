"""Run a generated pytest file against a module in an isolated temp directory.

SECURITY NOTE: this executes LLM-written code. It runs in a throwaway directory
with a timeout and without your API key in the environment, but it is NOT a
real sandbox. Do not point it at code you don't trust; use a container for that.
"""
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

SECRET_ENV_VARS = ("LLM_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY")

# pytest exit codes: 0 all passed, 1 some failed, 2 interrupted (e.g. collection
# error), 3 internal error, 4 usage error, 5 no tests collected.
EXIT_MEANINGS = {
    0: "all tests passed",
    1: "some tests failed",
    2: "interrupted / collection error",
    3: "pytest internal error",
    4: "pytest usage error",
    5: "no tests collected",
}


@dataclass
class RunResult:
    passed: bool
    returncode: int
    output: str
    n_passed: int = 0
    n_failed: int = 0
    timed_out: bool = False

    @property
    def failing_tests(self):
        """Test ids from pytest's 'FAILED path::name' summary lines."""
        return re.findall(r"^FAILED (\S+)", self.output, flags=re.MULTILINE)

    @property
    def summary(self) -> str:
        if self.timed_out:
            return "timed out"
        if self.passed:
            return f"{self.n_passed} passed"
        base = EXIT_MEANINGS.get(self.returncode, f"exit code {self.returncode}")
        if self.n_failed or self.n_passed:
            return f"{base} ({self.n_passed} passed, {self.n_failed} failed)"
        return base


def _count(output: str, word: str) -> int:
    m = re.search(rf"(\d+) {word}", output)
    return int(m.group(1)) if m else 0


def run_tests(module_name: str, source: str, tests: str, timeout: int = 30) -> RunResult:
    env = {k: v for k, v in os.environ.items() if k not in SECRET_ENV_VARS}
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    with tempfile.TemporaryDirectory(prefix="testgen_") as tmp:
        tmp_path = Path(tmp)
        (tmp_path / f"{module_name}.py").write_text(source, encoding="utf-8")
        (tmp_path / f"test_{module_name}.py").write_text(tests, encoding="utf-8")
        cmd = [sys.executable, "-m", "pytest", "-q", "--tb=short",
               "-p", "no:cacheprovider", f"test_{module_name}.py"]
        try:
            proc = subprocess.run(cmd, cwd=tmp, capture_output=True, text=True,
                                  timeout=timeout, env=env)
        except subprocess.TimeoutExpired as e:
            partial = e.stdout.decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
            return RunResult(False, -1, f"TIMEOUT after {timeout}s\n{partial}",
                             timed_out=True)

    output = proc.stdout + proc.stderr
    return RunResult(
        passed=proc.returncode == 0,
        returncode=proc.returncode,
        output=output,
        n_passed=_count(output, "passed"),
        n_failed=_count(output, "failed") + _count(output, "error"),
    )
