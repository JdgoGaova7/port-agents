"""The exact model, in OR-Tools CP-SAT: each vessel is a rectangle (hours x quay metres) that can't overlap another,
its length in hours depends on the cranes it gets, and the cranes in use never exceed the terminal's.

Operator requests become extra constraints (`fixed`, `earliest`, `positions`), which is how the LLM interface
re-plans without ever choosing the numbers itself.
"""
from dataclasses import dataclass, field

from ortools.sat.python import cp_model

from port_agents.domain.berth import Assignment, Instance, duration


@dataclass
class Constraints:
    fixed: dict[str, Assignment] = field(default_factory=dict)  # vessel -> must keep this assignment
    earliest: dict[str, int] = field(default_factory=dict)  # vessel -> can't start before (e.g. a delay)
    positions: dict[str, tuple[int, int]] = field(default_factory=dict)  # vessel -> stern within [lo, hi] metres
    max_cranes: dict[str, int] = field(default_factory=dict)  # vessel -> fewer cranes than usual


@dataclass
class Solution:
    plan: list[Assignment]
    status: str  # OPTIMAL, FEASIBLE, INFEASIBLE, UNKNOWN
    objective: int | None
    bound: int | None
    seconds: float


def solve(inst: Instance, extra: Constraints | None = None, time_limit: float = 60, workers: int = 8,
          hint: list[Assignment] | None = None) -> Solution:
    extra = extra or Constraints()
    m = cp_model.CpModel()
    horizon = max(v.arrival for v in inst.vessels) + sum(duration(v, 1) for v in inst.vessels)
    starts, positions, cranes, ends, t_iv, q_iv = {}, {}, {}, {}, [], []
    for v in inst.vessels:
        top = min(v.max_cranes, extra.max_cranes.get(v.id, v.max_cranes))
        lo, hi = extra.positions.get(v.id, (0, inst.quay_length - v.length))
        s = m.new_int_var(max(v.arrival, extra.earliest.get(v.id, 0)), horizon, f"s_{v.id}")
        p = m.new_int_var(lo, min(hi, inst.quay_length - v.length), f"p_{v.id}")
        c = m.new_int_var(1, top, f"c_{v.id}")
        d = m.new_int_var(duration(v, top), duration(v, 1), f"d_{v.id}")
        m.add_element(c, [0] + [duration(v, k) for k in range(1, top + 1)], d)
        e = m.new_int_var(0, horizon + duration(v, 1), f"e_{v.id}")
        t_iv.append(m.new_interval_var(s, d, e, f"t_{v.id}"))
        q_iv.append(m.new_fixed_size_interval_var(p, v.length, f"q_{v.id}"))
        if v.id in extra.fixed:
            a = extra.fixed[v.id]
            m.add(s == a.start)
            m.add(p == a.position)
            m.add(c == a.cranes)
        starts[v.id], positions[v.id], cranes[v.id], ends[v.id] = s, p, c, e
    m.add_no_overlap_2d(t_iv, q_iv)
    m.add_cumulative(t_iv, [cranes[v.id] for v in inst.vessels], inst.cranes)
    m.minimize(sum(v.weight * (ends[v.id] - v.arrival) for v in inst.vessels))
    if hint:
        for a in hint:
            m.add_hint(starts[a.vessel], a.start)
            m.add_hint(positions[a.vessel], a.position)
            m.add_hint(cranes[a.vessel], a.cranes)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit
    solver.parameters.num_workers = workers
    status = solver.solve(m)
    name = solver.status_name(status)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return Solution([], name, None, None, solver.wall_time)
    plan = [Assignment(v.id, solver.value(starts[v.id]), solver.value(positions[v.id]), solver.value(cranes[v.id]))
            for v in inst.vessels]
    return Solution(plan, name, int(solver.objective_value), int(solver.best_objective_bound), solver.wall_time)
