"""The LLM as the interface: 100 operator requests (English and Spanish, one or two asks each) over the benchmark
instances; is the constraint set it extracts exactly right, and what happens to the plan when it isn't.

usage: uv run scripts/interface_benchmark.py --model qwen3:4b-instruct
"""
import argparse
import json
from pathlib import Path

from port_agents.adapters.cpsat import solve
from port_agents.adapters.ollama import OllamaLLM
from port_agents.application.generator import generate
from port_agents.application.interface_agent import to_constraints, understand
from port_agents.application.requests import generate_requests, same
from port_agents.domain.berth import violations


def main(args):
    llm = OllamaLLM(args.model)
    rows = []
    for k, (n, seed) in enumerate([(n, s) for n in (8, 12, 16) for s in range(4)][: args.instances]):
        inst = generate(n, seed)
        plan = solve(inst, time_limit=30).plan
        for request, truth, lang in generate_requests(inst, args.per_instance, seed=1000 + k):
            parsed = understand(llm, inst, plan, request, args.mode)
            ok = same(parsed, truth)
            row = {"instance": inst.name, "request": request, "language": lang, "truth": truth, "parsed": parsed,
                   "exact": ok}
            if not ok:
                # what the solver does with the wrong constraints: is the resulting plan still valid for the truth?
                wrong = solve(inst, to_constraints(parsed, plan), time_limit=10, hint=plan)
                truth_c = to_constraints(truth, plan)
                row["plan_respects_truth"] = bool(wrong.plan) and respects(inst, wrong.plan, truth_c)
            rows.append(row)
            print(f"  {'OK ' if ok else 'BAD'} {request}", flush=True)
    out = Path("results/interface") / f"{args.model.replace(':', '_')}_{args.mode}-computes.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    es = [r for r in rows if r["language"] == "es"]
    en = [r for r in rows if r["language"] == "en"]
    summary = {"model": args.model, "mode": args.mode, "requests": len(rows),
               "exact": sum(r["exact"] for r in rows) / len(rows),
               "exact_english": sum(r["exact"] for r in en) / max(1, len(en)),
               "exact_spanish": sum(r["exact"] for r in es) / max(1, len(es)),
               "wrong_but_plan_still_respects_request": sum(r.get("plan_respects_truth", False) for r in rows),
               "rows": rows}
    out.write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n")
    print({k: v for k, v in summary.items() if k != "rows"})


def respects(inst, plan, c) -> bool:
    if violations(inst, plan):
        return False
    by = {a.vessel: a for a in plan}
    return (all(by[v] == a for v, a in c.fixed.items())
            and all(by[v].start >= t for v, t in c.earliest.items())
            and all(lo <= by[v].position <= hi for v, (lo, hi) in c.positions.items())
            and all(by[v].cranes <= k for v, k in c.max_cranes.items()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="qwen3:4b-instruct")
    parser.add_argument("--instances", type=int, default=10)
    parser.add_argument("--per-instance", type=int, default=10)
    parser.add_argument("--mode", choices=["code", "llm"], default="code", help="who adds a delay to the arrival")
    main(parser.parse_args())
