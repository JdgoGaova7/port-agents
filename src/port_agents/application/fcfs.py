"""First come, first served: what a planner does by hand. Each vessel, in order of arrival, takes the earliest hour
and the leftmost stretch of quay that are free, with as many cranes as it can take and the terminal has spare."""
from port_agents.domain.berth import Assignment, Instance, duration

STEP = 10  # metres


def fcfs(inst: Instance) -> list[Assignment]:
    plan: list[Assignment] = []
    placed: list[tuple[int, int, int, int, int]] = []  # start, end, position, length, cranes
    for v in sorted(inst.vessels, key=lambda v: (v.arrival, v.id)):
        t = v.arrival
        while True:
            choice = _fit(inst, placed, v, t)
            if choice:
                pos, c = choice
                d = duration(v, c)
                placed.append((t, t + d, pos, v.length, c))
                plan.append(Assignment(v.id, t, pos, c))
                break
            t += 1
    return plan


def _fit(inst, placed, v, t):
    for c in range(v.max_cranes, 0, -1):
        end = t + duration(v, c)
        busy = [p for p in placed if p[0] < end and t < p[1]]
        # cranes: the peak use over [t, end) happens at t or at the start of a busy vessel
        peaks = [sum(p[4] for p in busy if p[0] <= h < p[1]) for h in [t] + [p[0] for p in busy if p[0] > t]]
        if max(peaks, default=0) + c > inst.cranes:
            continue
        for pos in range(0, inst.quay_length - v.length + 1, STEP):
            if all(pos + v.length <= p[2] or p[2] + p[3] <= pos for p in busy):
                return pos, c
    return None
