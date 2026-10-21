"""Fail the build when the parts that must be right stop being right: CP-SAT has to return a plan the verifier
accepts, at the cost it claims, optimal on the small scenarios; and the LLM interface has to keep understanding
operator requests at least as well as when it was measured.

usage: uv run scripts/quality_gate.py
"""
import json
import sys
from pathlib import Path

from port_agents.adapters.cpsat import solve
from port_agents.application.fcfs import fcfs
from port_agents.application.generator import generate
from port_agents.domain.berth import cost, violations


def check_solver(sizes=(8, 12), seeds=range(10)) -> list[str]:
    failures = []
    for n in sizes:
        for s in seeds:
            inst = generate(n, s)
            sol = solve(inst, time_limit=30)
            if sol.status != "OPTIMAL":
                failures.append(f"{inst.name}: CP-SAT {sol.status}")
            elif violations(inst, sol.plan) or cost(inst, sol.plan) != sol.objective:
                failures.append(f"{inst.name}: verifier disagrees with CP-SAT")
            elif sol.objective > cost(inst, fcfs(inst)):
                failures.append(f"{inst.name}: optimum worse than FCFS")
    return failures


def check_interface(limits: dict) -> list[str]:
    failures = []
    for path in Path("results/interface").glob("*.json"):
        exact = json.loads(path.read_text())["exact"]
        floor = limits.get("min_interface_exact", 0)
        if exact < floor:
            failures.append(f"{path.stem}: interface exact match {exact:.2f} below {floor}")
    return failures


def main():
    limits = json.loads(Path("quality_gate.json").read_text())
    failures = check_solver() + check_interface(limits)
    if failures:
        print("quality gate FAILED:\n  " + "\n  ".join(failures))
        sys.exit(1)
    print("quality gate passed")


if __name__ == "__main__":
    main()
