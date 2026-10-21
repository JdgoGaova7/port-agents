"""The LLM as the interface: it reads what the operator asks for and turns it into constraints; CP-SAT picks the
numbers. The LLM never writes a schedule, so the plan is feasible and optimal for the constraints it understood, and
the only thing to measure is whether it understood them.
"""
import json

from port_agents.adapters.cpsat import Constraints, Solution, solve
from port_agents.domain.berth import Assignment, Instance
from port_agents.ports.llm import LLM

SCHEMA = {
    "type": "object",
    "properties": {
        "delays": {"type": "array", "items": {"type": "object", "properties": {
            "vessel": {"type": "string"}, "earliest_hour": {"type": "integer"}},
            "required": ["vessel", "earliest_hour"]}},
        "keep": {"type": "array", "items": {"type": "string"}},
        "positions": {"type": "array", "items": {"type": "object", "properties": {
            "vessel": {"type": "string"}, "min_metre": {"type": "integer"}, "max_metre": {"type": "integer"}},
            "required": ["vessel", "min_metre", "max_metre"]}},
        "max_cranes": {"type": "array", "items": {"type": "object", "properties": {
            "vessel": {"type": "string"}, "cranes": {"type": "integer"}}, "required": ["vessel", "cranes"]}},
    },
    "required": ["delays", "keep", "positions", "max_cranes"],
}

SYSTEM = """You translate a berth operator's request into constraints for a solver. Do not plan anything yourself.

The vessels, with their id, name, arrival hour and current plan (start hour, position in metres, cranes):
{vessels}

Constraint types:
- delays: a vessel cannot start before a given hour (for "arrives N hours late", earliest_hour = its arrival + N;
  for "not before hour H", earliest_hour = H).
- keep: vessels whose current assignment must not change.
- positions: a vessel's stern must be between min_metre and max_metre (the quay is {quay} m long).
- max_cranes: a vessel can get at most this many cranes (e.g. a crane breaks down on it).

Use vessel ids (like V03), never names. Leave a list empty if the request says nothing about it.
Reply with JSON only."""


def describe(inst: Instance, plan: list[Assignment]) -> str:
    current = {a.vessel: a for a in plan}
    rows = []
    for v in inst.vessels:
        a = current.get(v.id)
        now = f"start {a.start}, position {a.position}, cranes {a.cranes}" if a else "not planned"
        rows.append(f"{v.id} \"{v.name.split(' (')[0]}\", arrives {v.arrival}, length {v.length} m: {now}")
    return SYSTEM.format(vessels="\n".join(rows), quay=inst.quay_length)


def to_constraints(parsed: dict, plan: list[Assignment]) -> Constraints:
    current = {a.vessel: a for a in plan}
    return Constraints(
        fixed={v: current[v] for v in parsed.get("keep", []) if v in current},
        earliest={d["vessel"]: int(d["earliest_hour"]) for d in parsed.get("delays", [])},
        positions={p["vessel"]: (int(p["min_metre"]), int(p["max_metre"])) for p in parsed.get("positions", [])},
        max_cranes={c["vessel"]: int(c["cranes"]) for c in parsed.get("max_cranes", [])},
    )


def understand(llm: LLM, inst: Instance, plan: list[Assignment], request: str) -> dict:
    reply = llm.chat([{"role": "system", "content": describe(inst, plan)}, {"role": "user", "content": request}],
                     schema=SCHEMA)
    try:
        return json.loads(reply)
    except json.JSONDecodeError:
        return {"delays": [], "keep": [], "positions": [], "max_cranes": []}


def replan(llm: LLM, inst: Instance, plan: list[Assignment], request: str,
           time_limit: float = 30) -> tuple[dict, Solution]:
    parsed = understand(llm, inst, plan, request)
    return parsed, solve(inst, to_constraints(parsed, plan), time_limit=time_limit, hint=plan)
