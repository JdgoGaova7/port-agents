"""The berth allocation and quay crane assignment problem (BACAP), continuous quay, hourly time.

Each vessel arrives at a known hour and needs a stretch of quay as long as the ship and some quay cranes. With more
cranes it leaves sooner: handling takes ceil(work / cranes) hours. Two vessels can't use the same metres of quay at the
same time, and the terminal has a fixed number of cranes. The goal is to minimize the weighted time vessels spend in
port (waiting plus handling), which is what shipping lines pay attention to.
"""
from dataclasses import dataclass
from math import ceil


@dataclass(frozen=True)
class Vessel:
    id: str
    name: str
    arrival: int  # hour
    length: int  # metres, including the safety gap to the next ship
    work: int  # crane-hours
    max_cranes: int
    weight: int = 1  # contract priority


@dataclass(frozen=True)
class Instance:
    name: str
    quay_length: int
    cranes: int
    vessels: tuple[Vessel, ...]

    def vessel(self, id: str) -> Vessel:
        return next(v for v in self.vessels if v.id == id)


@dataclass(frozen=True)
class Assignment:
    vessel: str
    start: int
    position: int  # metre where the ship's stern sits
    cranes: int


def duration(v: Vessel, cranes: int) -> int:
    return ceil(v.work / cranes)


def violations(inst: Instance, plan: list[Assignment]) -> list[str]:
    """Every reason the plan can't be executed, in words a planner (or an LLM) can act on. Empty means feasible."""
    out = []
    ids = [a.vessel for a in plan]
    known = {v.id for v in inst.vessels}
    out += [f"{v} is not in this instance" for v in ids if v not in known]
    out += [f"{v} is missing from the plan" for v in sorted(known - set(ids))]
    out += [f"{v} is planned more than once" for v in sorted({i for i in ids if ids.count(i) > 1})]
    plan = [a for a in plan if a.vessel in known]
    for a in plan:
        v = inst.vessel(a.vessel)
        if a.start < v.arrival:
            out.append(f"{v.id} starts at hour {a.start}, before it arrives at hour {v.arrival}")
        if a.position < 0 or a.position + v.length > inst.quay_length:
            out.append(f"{v.id} at metre {a.position} with length {v.length} m does not fit on the "
                       f"{inst.quay_length} m quay")
        if not 1 <= a.cranes <= v.max_cranes:
            out.append(f"{v.id} gets {a.cranes} cranes; it can take between 1 and {v.max_cranes}")
    spans = {a.vessel: (a.start, a.start + duration(inst.vessel(a.vessel), max(1, a.cranes))) for a in plan}
    for i, a in enumerate(plan):
        for b in plan[i + 1:]:
            (s1, e1), (s2, e2) = spans[a.vessel], spans[b.vessel]
            la, lb = inst.vessel(a.vessel).length, inst.vessel(b.vessel).length
            if s1 < e2 and s2 < e1 and a.position < b.position + lb and b.position < a.position + la:
                out.append(f"{a.vessel} and {b.vessel} overlap: both use metres "
                           f"{max(a.position, b.position)}-{min(a.position + la, b.position + lb)} "
                           f"between hours {max(s1, s2)} and {min(e1, e2)}")
    events = sorted({t for s, e in spans.values() for t in (s, e)})
    for t in events:
        used = sum(a.cranes for a in plan if spans[a.vessel][0] <= t < spans[a.vessel][1])
        if used > inst.cranes:
            out.append(f"at hour {t}, {used} cranes are in use and the terminal has {inst.cranes}")
            break
    return out


def cost(inst: Instance, plan: list[Assignment]) -> int:
    """Weighted hours in port: sum of weight x (departure - arrival)."""
    total = 0
    for a in plan:
        v = inst.vessel(a.vessel)
        total += v.weight * (a.start + duration(v, a.cranes) - v.arrival)
    return total


def lower_bound(inst: Instance) -> int:
    """Every vessel berths on arrival with all the cranes it can take: no plan can cost less."""
    return sum(v.weight * duration(v, v.max_cranes) for v in inst.vessels)
