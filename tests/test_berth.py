from port_agents.adapters.cpsat import Constraints, solve
from port_agents.application.fcfs import fcfs
from port_agents.application.generator import generate
from port_agents.domain.berth import Assignment, Instance, Vessel, cost, duration, lower_bound, violations

A = Vessel("A", "Aurora", arrival=0, length=300, work=20, max_cranes=4, weight=2)
B = Vessel("B", "Baru", arrival=2, length=200, work=9, max_cranes=2)
TINY = Instance("tiny", quay_length=400, cranes=4, vessels=(A, B))


def test_duration_rounds_up():
    assert duration(A, 4) == 5 and duration(A, 3) == 7 and duration(B, 2) == 5


def test_feasible_plan_and_cost():
    plan = [Assignment("A", 0, 0, 4), Assignment("B", 5, 0, 2)]
    assert violations(TINY, plan) == []
    assert cost(TINY, plan) == 2 * 5 + (5 + 5 - 2)


def test_each_kind_of_violation_is_named():
    plan = [Assignment("A", 0, 0, 4), Assignment("B", 1, 150, 3), Assignment("Z", 0, 0, 1)]
    text = " | ".join(violations(TINY, plan))
    assert "Z is not in this instance" in text
    assert "B starts at hour 1, before it arrives at hour 2" in text
    assert "B gets 3 cranes" in text
    assert "A and B overlap" in text
    assert "cranes are in use and the terminal has 4" in text
    assert violations(TINY, [Assignment("A", 0, 200, 4)]) == [
        "B is missing from the plan", "A at metre 200 with length 300 m does not fit on the 400 m quay"]


def test_cpsat_is_optimal_and_feasible_on_the_tiny_case():
    sol = solve(TINY)
    assert sol.status == "OPTIMAL" and violations(TINY, sol.plan) == []
    # A takes all 4 cranes from hour 0 to 5; B waits or shares: best is B at 5 with 2 cranes, or A with 2 cranes
    assert sol.objective == cost(TINY, sol.plan) >= lower_bound(TINY)


def test_cpsat_respects_operator_constraints():
    sol = solve(TINY, Constraints(earliest={"A": 3}, positions={"B": (200, 200)}))
    a = next(x for x in sol.plan if x.vessel == "A")
    b = next(x for x in sol.plan if x.vessel == "B")
    assert a.start >= 3 and b.position == 200 and violations(TINY, sol.plan) == []
    fixed = solve(TINY, Constraints(fixed={"B": Assignment("B", 2, 0, 2)}))
    assert Assignment("B", 2, 0, 2) in fixed.plan


def test_fcfs_is_feasible_and_never_better_than_the_optimum():
    for seed in range(5):
        inst = generate(10, seed)
        plan = fcfs(inst)
        assert violations(inst, plan) == []
        opt = solve(inst, time_limit=20)
        assert opt.status in ("OPTIMAL", "FEASIBLE")
        assert violations(inst, opt.plan) == []
        assert lower_bound(inst) <= opt.objective <= cost(inst, plan)


def test_generator_is_seeded():
    assert generate(8, 3) == generate(8, 3) and generate(8, 3) != generate(8, 4)
