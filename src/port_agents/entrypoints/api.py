"""HTTP API for the berth planning board.

GET  /instances               the benchmark instances
GET  /instances/{name}        vessels and every planner's plan with its cost and violations (FCFS, CP-SAT, and the
                              LLM's plans when the benchmark has run)
POST /replan                  an operator request in words -> the constraints the LLM understood -> CP-SAT's new plan
GET  /results                 benchmark summaries
GET  /health
"""
import json
import os
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from port_agents.adapters.cpsat import solve
from port_agents.application.fcfs import fcfs
from port_agents.application.generator import generate
from port_agents.application.interface_agent import replan
from port_agents.domain.berth import Assignment, Instance, cost, duration, lower_bound, violations

DATA = Path(os.environ.get("PA_DATA", "data"))
RESULTS = Path(os.environ.get("PA_RESULTS", "results"))
MODEL = os.environ.get("PA_MODEL", "qwen3:4b-instruct")
OLLAMA = os.environ.get("OLLAMA_URL", "http://localhost:11434")
NAMES = [f"n{n}-s{s}" for n in (8, 12, 16) for s in range(10)]

app = FastAPI(title="port-agents")
app.add_middleware(CORSMiddleware, allow_origins=os.environ.get("PA_CORS", "http://localhost:5177").split(","),
                   allow_methods=["*"], allow_headers=["*"])


def instance(name: str) -> Instance:
    if name not in NAMES:
        raise HTTPException(404, f"unknown instance {name}")
    n, s = name[1:].split("-s")
    return generate(int(n), int(s))


@lru_cache
def optimum(name: str) -> list[Assignment]:
    return solve(instance(name), time_limit=30).plan


@lru_cache
def llm_plans() -> dict:
    path = DATA / "plans" / f"{MODEL.replace(':', '_')}.jsonl"
    if not path.exists():
        return {}
    return {r["instance"]: r["plans"] for r in map(json.loads, path.open())}


def view(inst: Instance, plan: list[Assignment] | None) -> dict | None:
    if plan is None:
        return None
    known = {v.id for v in inst.vessels}
    ok = [a for a in plan if a.vessel in known]
    return {"assignments": [{**a.__dict__, "end": a.start + duration(inst.vessel(a.vessel), max(1, a.cranes))}
                            for a in ok],
            "violations": violations(inst, plan), "cost": cost(inst, ok) if ok else None}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/instances")
def instances():
    return NAMES


@app.get("/instances/{name}")
def get_instance(name: str):
    inst = instance(name)
    plans = {"fcfs": fcfs(inst), "cpsat": optimum(name)}
    for k, p in llm_plans().get(name, {}).items():
        if k != "cpsat":
            plans[k] = [Assignment(**a) for a in p] if p is not None else None
    return {"name": name, "quay_length": inst.quay_length, "cranes": inst.cranes, "lower_bound": lower_bound(inst),
            "vessels": [v.__dict__ for v in inst.vessels], "plans": {k: view(inst, p) for k, p in plans.items()}}


class ReplanRequest(BaseModel):
    instance: str
    request: str
    plan: list[dict] | None = None  # the plan on the board; the optimum when omitted


@app.post("/replan")
def post_replan(body: ReplanRequest):
    from port_agents.adapters.ollama import OllamaLLM

    inst = instance(body.instance)
    current = [Assignment(**a) for a in body.plan] if body.plan else optimum(body.instance)
    parsed, sol = replan(OllamaLLM(MODEL, url=OLLAMA), inst, current, body.request)
    before = {a.vessel: a for a in current}
    changed = [a.vessel for a in sol.plan if before.get(a.vessel) != a]
    return {"understood": parsed, "status": sol.status, "plan": view(inst, sol.plan) if sol.plan else None,
            "previous_cost": cost(inst, current), "changed": changed, "seconds": round(sol.seconds, 2)}


@app.get("/results")
def results():
    out = {}
    for kind in ("humaneval", "planning", "interface"):
        for p in sorted((RESULTS / kind).glob("*.json")):
            data = json.loads(p.read_text())
            out.setdefault(kind, {})[p.stem] = {k: v for k, v in data.items() if k != "rows"}
    return out
