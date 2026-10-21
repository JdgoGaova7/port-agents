import json

from fastapi.testclient import TestClient

from port_agents.entrypoints import api


class FakeOllama:
    def __init__(self, *args, **kwargs):
        pass

    def chat(self, messages, schema=None, temperature=None):
        return json.dumps({"late": [{"vessel": "V03", "hours": 9}], "not_before": [], "keep": [], "positions": [],
                           "max_cranes": []})


def test_instance_has_fcfs_and_optimal_plans():
    c = TestClient(api.app)
    assert "n8-s0" in c.get("/instances").json()
    d = c.get("/instances/n8-s0").json()
    assert d["plans"]["cpsat"]["violations"] == [] and d["plans"]["fcfs"]["violations"] == []
    assert d["lower_bound"] <= d["plans"]["cpsat"]["cost"] <= d["plans"]["fcfs"]["cost"]
    assert all(a["end"] > a["start"] for a in d["plans"]["cpsat"]["assignments"])
    assert c.get("/instances/n99-s0").status_code == 404


def test_replan_applies_what_the_llm_understood(monkeypatch):
    monkeypatch.setattr("port_agents.adapters.ollama.OllamaLLM", FakeOllama)
    c = TestClient(api.app)
    r = c.post("/replan", json={"instance": "n8-s0", "request": "Caribe is 9 hours late"}).json()
    v03 = next(a for a in r["plan"]["assignments"] if a["vessel"] == "V03")
    assert r["understood"]["delays"][0]["vessel"] == "V03" and v03["start"] >= 45
    assert "V03" in r["changed"] and r["plan"]["violations"] == []
