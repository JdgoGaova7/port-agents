from port_agents.application.generator import generate
from port_agents.application.requests import generate_requests, same


def test_requests_name_ships_and_carry_their_truth():
    inst = generate(12, 0)
    reqs = generate_requests(inst, 30, seed=1)
    assert reqs == generate_requests(inst, 30, seed=1)
    names = [v.name.split(" (")[0] for v in inst.vessels]
    assert {lang for _, _, lang in reqs} == {"en", "es"}
    for text, truth, _ in reqs:
        assert any(n in text for n in names)
        assert "V0" not in text and "V1" not in text  # people use names, not ids
        assert sum(len(v) for v in truth.values()) in (1, 2)


def test_same_ignores_order_and_key_order():
    a = {"delays": [{"vessel": "V01", "earliest_hour": 5}], "keep": ["V02", "V03"], "positions": [], "max_cranes": []}
    b = {"keep": ["V03", "V02"], "delays": [{"earliest_hour": 5, "vessel": "V01"}], "positions": [], "max_cranes": []}
    assert same(a, b)
    assert not same(a, {**b, "keep": ["V02"]})
