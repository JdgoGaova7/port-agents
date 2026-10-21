"""Who plans the berth best: first come first served, the LLM alone, the LLM with Reflexion on the exact verifier,
and CP-SAT. Same instances for all (8, 12 and 16 vessels, 10 seeds each).

Resumable: one JSON line per instance in data/plans/<model>.jsonl.

usage: uv run scripts/plan_benchmark.py --model qwen3:4b-instruct
"""
import argparse
import json
import time
from pathlib import Path

from port_agents.adapters.cpsat import solve
from port_agents.adapters.ollama import OllamaLLM
from port_agents.application.fcfs import fcfs
from port_agents.application.generator import generate
from port_agents.application.planner_agent import plan_with_reflexion
from port_agents.domain.berth import cost, lower_bound

SIZES, SEEDS = (8, 12, 16), range(10)


def main(args):
    out = Path("data/plans") / f"{args.model.replace(':', '_')}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    done = {json.loads(line)["instance"] for line in out.open()} if out.exists() else set()
    llm = OllamaLLM(args.model, num_ctx=16384, max_tokens=4096)
    with out.open("a") as f:
        for n in SIZES:
            for seed in SEEDS:
                inst = generate(n, seed)
                if inst.name in done:
                    continue
                opt = solve(inst, time_limit=120)
                start = time.time()
                trace = plan_with_reflexion(llm, inst, args.max_iters)
                llm_seconds = time.time() - start
                best = trace.best
                row = {"instance": inst.name, "vessels": n, "lower_bound": lower_bound(inst),
                       "cpsat": {"cost": opt.objective, "status": opt.status, "seconds": round(opt.seconds, 2)},
                       "fcfs": {"cost": cost(inst, fcfs(inst))},
                       "llm_once": {"feasible": not trace.first.violations, "cost": trace.first.cost,
                                    "violations": len(trace.first.violations)},
                       "llm_reflexion": {"feasible": best is not None, "cost": best.cost if best else None,
                                         "attempts": len(trace.attempts), "seconds": round(llm_seconds, 1),
                                         "violations_per_attempt": [len(a.violations) for a in trace.attempts]},
                       "reflections": trace.reflections,
                       "plans": {"cpsat": [a.__dict__ for a in opt.plan],
                                 "llm_once": [a.__dict__ for a in trace.first.plan],
                                 "llm_reflexion": [a.__dict__ for a in best.plan] if best else None}}
                f.write(json.dumps(row) + "\n")
                f.flush()
                print(f"  {inst.name:8} opt {opt.objective:4} fcfs {row['fcfs']['cost']:4} "
                      f"llm {trace.first.cost} -> {best.cost if best else None} "
                      f"violations {row['llm_reflexion']['violations_per_attempt']}", flush=True)
    summarize(out)


def gap(c, opt):
    return 100 * (c - opt) / opt


def summarize(path: Path):
    rows = [json.loads(line) for line in path.open()]
    summary = {"model": path.stem}
    for n in SIZES:
        rs = [r for r in rows if r["vessels"] == n]
        if not rs:
            continue
        s = {"instances": len(rs), "cpsat_optimal": sum(r["cpsat"]["status"] == "OPTIMAL" for r in rs),
             "fcfs_gap_pct": sum(gap(r["fcfs"]["cost"], r["cpsat"]["cost"]) for r in rs) / len(rs)}
        for k in ("llm_once", "llm_reflexion"):
            ok = [r for r in rs if r[k]["feasible"]]
            s[f"{k}_feasible"] = len(ok) / len(rs)
            s[f"{k}_gap_pct_when_feasible"] = (sum(gap(r[k]["cost"], r["cpsat"]["cost"]) for r in ok) / len(ok)
                                              if ok else None)
            s[f"{k}_beats_fcfs"] = sum(r[k]["feasible"] and r[k]["cost"] < r["fcfs"]["cost"] for r in rs)
        summary[f"n{n}"] = s
    Path("results/planning").mkdir(parents=True, exist_ok=True)
    Path(f"results/planning/{path.stem}.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="qwen3:4b-instruct")
    parser.add_argument("--max-iters", type=int, default=5)
    main(parser.parse_args())
