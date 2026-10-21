import json

from port_agents.adapters.cpsat import solve
from port_agents.application.interface_agent import replan, to_constraints
from port_agents.application.planner_agent import describe, parse, plan_with_reflexion
from port_agents.domain.berth import Assignment, Instance, Vessel, lower_bound

A = Vessel("V01", "Aurora (panamax)", arrival=0, length=300, work=20, max_cranes=4, weight=2)
B = Vessel("V02", "Baru (feeder)", arrival=2, length=200, work=9, max_cranes=2)
INST = Instance("tiny", quay_length=600, cranes=6, vessels=(A, B))


def plan_json(*assignments):
    return json.dumps({"assignments": [a.__dict__ for a in assignments]})


class Scripted:
    name = "scripted"

    def __init__(self, replies):
        self.replies = list(replies)
        self.prompts = []

    def chat(self, messages, schema=None, temperature=None):
        self.prompts.append(messages[-1]["content"])
        return self.replies.pop(0)


def test_describe_and_parse():
    text = describe(INST)
    assert "V01, 0, 300, 20, 4, 2" in text and "600 metres" in text
    assert parse("not json") == [] and parse('{"assignments": [{"vessel": "V01"}]}') == []
    assert parse(plan_json(Assignment("V01", 0, 0, 4))) == [Assignment("V01", 0, 0, 4)]


def test_reflexion_planner_learns_from_the_verifier():
    overlap = plan_json(Assignment("V01", 0, 0, 4), Assignment("V02", 2, 100, 2))
    good = plan_json(Assignment("V01", 0, 0, 4), Assignment("V02", 2, 300, 2))
    llm = Scripted([overlap, "They overlap; move V02 past metre 300.", good])
    trace = plan_with_reflexion(llm, INST)
    assert trace.first.violations and "overlap" in trace.first.violations[0]
    assert "NOT feasible" in llm.prompts[1] and "move V02 past metre 300" in llm.prompts[2]
    # the second plan reaches the lower bound, so the loop stops early
    assert trace.best.cost == lower_bound(INST) and len(trace.attempts) == 2


def test_interface_turns_a_request_into_solver_constraints():
    plan = solve(INST).plan
    parsed = {"delays": [{"vessel": "V02", "earliest_hour": 5}], "keep": ["V01"], "positions": [],
              "max_cranes": [{"vessel": "V02", "cranes": 1}]}
    c = to_constraints(parsed, plan)
    assert c.earliest == {"V02": 5} and c.max_cranes == {"V02": 1} and "V01" in c.fixed
    said = {"late": [{"vessel": "V02", "hours": 3}], "not_before": [], "keep": ["V01"], "positions": [],
            "max_cranes": [{"vessel": "V02", "cranes": 1}]}
    got, sol = replan(Scripted([json.dumps(said)]), INST, plan, "Baru is 3 hours late and lost a crane")
    b = next(a for a in sol.plan if a.vessel == "V02")
    assert got == parsed and b.start >= 5 and b.cranes == 1
    assert next(a for a in sol.plan if a.vessel == "V01") == next(a for a in plan if a.vessel == "V01")


def test_code_mode_does_the_arithmetic():
    from port_agents.application.interface_agent import describe as describe_iface
    from port_agents.application.interface_agent import resolve

    parsed = {"late": [{"vessel": "V02", "hours": 6}, {"vessel": "V99", "hours": 1}],
              "not_before": [{"vessel": "V01", "hour": 40}], "keep": [], "positions": [], "max_cranes": []}
    assert resolve(parsed, INST)["delays"] == [{"vessel": "V02", "earliest_hour": 8},
                                               {"vessel": "V01", "earliest_hour": 40}]
    text = describe_iface(INST, [], "code")
    assert "- late:" in text and "earliest_hour" not in text and "- keep:" in text
