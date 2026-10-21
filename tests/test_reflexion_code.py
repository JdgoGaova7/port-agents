from port_agents.adapters.sandbox import run
from port_agents.application.reflexion_code import extract_code, hidden_pass, parse_tests, reflexion, run_tests

PROMPT = 'def add(a, b):\n    """Return a + b."""\n'
WRONG = "def add(a, b):\n    return a - b\n"
RIGHT = "def add(a, b):\n    return a + b\n"


class ScriptedLLM:
    """Answers by role: first a wrong implementation, then the right one after a reflection."""

    name = "scripted"

    def __init__(self):
        self.calls = []
        self.impls = [WRONG, RIGHT]

    def chat(self, messages, schema=None, temperature=None):
        system = messages[0]["content"]
        self.calls.append(system.split(".")[0])
        if "unit tests for functions" in system:
            return "```python\nassert add(1, 2) == 3\nassert add(0, 0) == 0\nassert add(1,\nprint('x')\n```"
        if "explain why your implementation is wrong" in system:
            return "It subtracts instead of adding."
        return f"```python\n{self.impls.pop(0)}```"


def test_extract_and_parse():
    assert extract_code("text\n```python\nx = 1\n```\nmore") == "x = 1\n"
    assert parse_tests("assert add(1, 2) == 3\nassert add(1,\nassert other(1) == 2\nassert add(1, 2) == 3", "add") == [
        "assert add(1, 2) == 3"]


def test_sandbox_isolates_and_times_out():
    assert run("print(1)").passed
    assert not run("raise SystemExit(3)").passed
    assert "timed out" in run("while True: pass", timeout=1).output


def test_run_tests_feedback_names_failures():
    ok, feedback = run_tests(WRONG, ["assert add(1, 2) == 3", "assert add(0, 0) == 0"])
    assert not ok and "Tests failed:\nassert add(1, 2) == 3" in feedback


def test_reflexion_loop_fixes_with_reflection():
    llm = ScriptedLLM()
    trace = reflexion(llm, "t/0", PROMPT, "add")
    assert trace.implementations == [WRONG, RIGHT]
    assert trace.reflections == ["It subtracts instead of adding."]
    assert trace.internal_pass == [False, True]
    assert hidden_pass(trace.submission, "def check(f):\n    assert f(2, 2) == 4", "add")
    assert not hidden_pass(WRONG, "def check(f):\n    assert f(2, 2) == 4", "add")


def test_dropped_typing_imports_do_not_fail_a_correct_solution():
    code = "def first(xs: List[int]) -> int:\n    return xs[0]\n"
    assert run_tests(code, ["assert first([3, 4]) == 3"])[0]
    assert hidden_pass(code, "def check(f):\n    assert f([1]) == 1", "first")
