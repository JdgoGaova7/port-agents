"""Reflexion for code (Shinn et al., 2023, section 4.3), as in the authors' programming runs:

1. the actor writes an implementation from the signature and docstring;
2. the model writes its own unit tests (kept only if they parse, at most 6), and runs them: the internal evaluator;
3. if a test fails, a self-reflection explains in a few sentences why the implementation is wrong;
4. the actor tries again with its last implementation, the test feedback and the reflection (memory of 1);
5. it stops when its own tests pass or after `max_iters`; the last implementation is the submission.

The hidden HumanEval tests are only used to score the submission (pass@1), never shown to the agent.
"""
import ast
import re
from dataclasses import dataclass, field

from port_agents.adapters.sandbox import run
from port_agents.ports.llm import LLM

SIMPLE = ("You are an AI that only responds with python code, NOT ENGLISH. You will be given a function signature and "
          "its docstring by the user. Write your full implementation (restate the function signature).")
REFLEXION = ("You are an AI Python assistant. You will be given your past function implementation, a series of unit "
             "tests, and a hint to change the implementation appropriately. Write your full implementation (restate "
             "the function signature).")
SELF_REFLECTION = ("You are a Python programming assistant. You will be given a function implementation and a "
                   "series of unit tests. Your goal is to write a few sentences to explain why your implementation is "
                   "wrong as indicated by the tests. You will need this as a hint when you try again later. Only "
                   "provide the few sentence description in your answer, not the implementation.")
TESTS = ("You are an AI coding assistant that can write unique, diverse, and intuitive unit tests for functions given "
         "the signature and docstring. Reply with one `assert` statement per line and nothing else.")
MAX_TESTS = 6
# as in the authors' executor: models restate the signature and often drop the prompt's imports (List, Tuple...)
IMPORT_HEADER = ("from typing import *\nimport math\nimport re\nimport sys\nimport copy\nimport datetime\n"
                 "import itertools\nimport collections\nimport heapq\nimport statistics\nimport functools\n"
                 "import hashlib\nimport string\nfrom collections import *\n\n")


@dataclass
class Trace:
    task_id: str
    implementations: list[str] = field(default_factory=list)
    reflections: list[str] = field(default_factory=list)
    tests: list[str] = field(default_factory=list)
    internal_pass: list[bool] = field(default_factory=list)

    @property
    def submission(self) -> str:
        return self.implementations[-1]


def extract_code(reply: str) -> str:
    blocks = re.findall(r"```(?:python|py)?\n(.*?)```", reply, flags=re.S)
    return max(blocks, key=len) if blocks else reply.strip()


def parse_tests(reply: str, entry_point: str) -> list[str]:
    tests = []
    for raw in extract_code(reply).splitlines():
        line = raw.strip()
        if not line.startswith("assert") or entry_point not in line:
            continue
        try:
            ast.parse(line)
        except SyntaxError:
            continue
        tests.append(line)
    return list(dict.fromkeys(tests))[:MAX_TESTS]


def run_tests(code: str, tests: list[str], timeout: float = 5) -> tuple[bool, str]:
    """Each test on its own, so the feedback says which passed and which failed, as in the paper."""
    passed, failed = [], []
    for t in tests:
        r = run(IMPORT_HEADER + code + "\n\n" + t + "\n", timeout)
        if r.passed:
            passed.append(t)
        else:
            last = r.output.strip().splitlines()[-1] if r.output.strip() else "failed"
            failed.append(f"{t} # output: {last}")
    feedback = "Tested passed:\n" + "\n".join(passed) + "\n\nTests failed:\n" + "\n".join(failed)
    return not failed, feedback


def reflexion(llm: LLM, task_id: str, prompt: str, entry_point: str, max_iters: int = 5) -> Trace:
    trace = Trace(task_id)
    code = extract_code(llm.chat([{"role": "system", "content": SIMPLE}, {"role": "user", "content": prompt}]))
    trace.implementations.append(code)
    trace.tests = parse_tests(llm.chat([{"role": "system", "content": TESTS},
                                        {"role": "user", "content": prompt}]), entry_point)
    for _ in range(max_iters - 1):
        ok, feedback = run_tests(code, trace.tests)
        trace.internal_pass.append(ok)
        if ok or not trace.tests:
            return trace
        reflection = llm.chat([{"role": "system", "content": SELF_REFLECTION},
                               {"role": "user", "content": f"{code}\n\n{feedback}"}])
        trace.reflections.append(reflection)
        code = extract_code(llm.chat([
            {"role": "system", "content": REFLEXION},
            {"role": "user", "content": f"[previous impl]:\n```python\n{code}\n```\n\n[unit test results from previous "
                                        f"impl]:\n{feedback}\n\n[reflection on previous impl]:\n{reflection}\n\n"
                                        f"[improved impl]:\n{prompt}"},
        ]))
        trace.implementations.append(code)
    trace.internal_pass.append(run_tests(code, trace.tests)[0])
    return trace


def hidden_pass(code: str, test: str, entry_point: str) -> bool:
    """HumanEval's own check: the hidden `check(candidate)` function on the submission."""
    return run(f"{IMPORT_HEADER}{code}\n\n{test}\n\ncheck({entry_point})\n", timeout=15).passed
