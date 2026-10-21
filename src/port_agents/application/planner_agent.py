"""The LLM as the planner: it writes the berth plan itself, and Reflexion turns the verifier's verdict (violations,
or the cost against a lower bound) into a lesson for the next attempt.

The evaluator here is exact, not self-written tests: the plan is checked against every constraint and costed. That is
the most favourable setting Reflexion can get; if the LLM still can't plan well, the problem is the LLM as optimizer.
"""
import json
from dataclasses import dataclass, field

from port_agents.domain.berth import Assignment, Instance, cost, lower_bound, violations
from port_agents.ports.llm import LLM

SCHEMA = {
    "type": "object",
    "properties": {"assignments": {"type": "array", "items": {
        "type": "object",
        "properties": {"vessel": {"type": "string"}, "start": {"type": "integer"}, "position": {"type": "integer"},
                       "cranes": {"type": "integer"}},
        "required": ["vessel", "start", "position", "cranes"]}}},
    "required": ["assignments"],
}

PLANNER = """You are the berth planner of a container terminal. Assign every vessel a berthing hour, a quay position
and a number of quay cranes.

Rules:
- A vessel cannot berth before its arrival hour.
- It occupies the quay from `position` to `position + length` metres; this must lie within 0 and {quay} metres.
- It gets between 1 and its max cranes; it stays at the berth for ceil(work / cranes) hours.
- Two vessels cannot occupy the same metres of quay at the same time.
- At no hour can more than {cranes} cranes be in use in total.

Goal: minimize the sum over vessels of weight x (departure hour - arrival hour).

Vessels (id, arrival hour, length m, work crane-hours, max cranes, weight):
{table}

Reply with JSON: {{"assignments": [{{"vessel": ..., "start": ..., "position": ..., "cranes": ...}}, ...]}}"""

REFLECT = ("You are reviewing your own berth plan. You will get the plan and the verifier's verdict. In a few "
           "sentences, explain what was wrong and what to change next time. Do not write a new plan.")


@dataclass
class Attempt:
    plan: list[Assignment]
    violations: list[str]
    cost: int | None


@dataclass
class PlannerTrace:
    instance: str
    attempts: list[Attempt] = field(default_factory=list)
    reflections: list[str] = field(default_factory=list)

    @property
    def first(self) -> Attempt:
        return self.attempts[0]

    @property
    def best(self) -> Attempt | None:
        feasible = [a for a in self.attempts if not a.violations]
        return min(feasible, key=lambda a: a.cost) if feasible else None


def describe(inst: Instance) -> str:
    rows = [f"{v.id}, {v.arrival}, {v.length}, {v.work}, {v.max_cranes}, {v.weight}" for v in inst.vessels]
    return PLANNER.format(quay=inst.quay_length, cranes=inst.cranes, table="\n".join(rows))


def parse(reply: str) -> list[Assignment]:
    try:
        items = json.loads(reply).get("assignments", [])
        return [Assignment(str(a["vessel"]), int(a["start"]), int(a["position"]), int(a["cranes"])) for a in items]
    except (json.JSONDecodeError, KeyError, TypeError, ValueError, AttributeError):
        return []


def verdict(inst: Instance, plan: list[Assignment]) -> Attempt:
    v = violations(inst, plan) if plan else ["the reply was not a valid plan"]
    return Attempt(plan, v, None if v else cost(inst, plan))


def feedback(inst: Instance, a: Attempt) -> str:
    if a.violations:
        shown = a.violations[:15]
        more = f"\n(and {len(a.violations) - 15} more)" if len(a.violations) > 15 else ""
        return "The plan is NOT feasible:\n- " + "\n- ".join(shown) + more
    return (f"The plan is feasible. Its cost is {a.cost}; no plan can cost less than {lower_bound(inst)} "
            f"(every vessel berthing on arrival with all its cranes). Try to reduce waiting.")


def plan_with_reflexion(llm: LLM, inst: Instance, max_iters: int = 5) -> PlannerTrace:
    trace = PlannerTrace(inst.name)
    task = describe(inst)
    messages = [{"role": "user", "content": task}]
    for i in range(max_iters):
        a = verdict(inst, parse(llm.chat(messages, schema=SCHEMA)))
        trace.attempts.append(a)
        if i == max_iters - 1 or (not a.violations and a.cost == lower_bound(inst)):
            break
        plan_json = json.dumps({"assignments": [x.__dict__ for x in a.plan]})
        reflection = llm.chat([{"role": "system", "content": REFLECT},
                               {"role": "user", "content": f"{task}\n\nYour plan:\n{plan_json}\n\nVerdict:\n"
                                                           f"{feedback(inst, a)}"}])
        trace.reflections.append(reflection)
        messages = [{"role": "user", "content": f"{task}\n\nYour previous plan:\n{plan_json}\n\nVerifier:\n"
                                                f"{feedback(inst, a)}\n\nYour reflection:\n{reflection}\n\n"
                                                f"Write an improved plan."}]
    return trace
