"""Run model-written Python in a separate, isolated interpreter with a timeout, in an empty temp dir."""
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Run:
    passed: bool
    output: str


def run(code: str, timeout: float = 10) -> Run:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "program.py"
        path.write_text(code)
        try:
            p = subprocess.run([sys.executable, "-I", str(path)], cwd=tmp, capture_output=True, text=True,
                               timeout=timeout, env={"PATH": "/usr/bin:/bin"}, check=False)
        except subprocess.TimeoutExpired:
            return Run(False, f"timed out after {timeout:.0f} s")
        return Run(p.returncode == 0, (p.stdout + p.stderr)[-2000:])
