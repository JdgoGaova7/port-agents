"""Reflexion on HumanEval (164 Python problems) with a local model: pass@1 of the first implementation (the base
strategy, one sample) and of the Reflexion submission, plus the paper's table of how good the model's own tests are.

Resumable: one JSON line per problem in data/humaneval/<model>.jsonl.

usage: uv run --group bench scripts/humaneval.py --model qwen3:4b-instruct
"""
import argparse
import json
from pathlib import Path

import datasets

from port_agents.adapters.ollama import OllamaLLM
from port_agents.application.reflexion_code import hidden_pass, reflexion


def main(args):
    problems = datasets.load_dataset("openai/openai_humaneval", split="test")
    out = Path("data/humaneval") / f"{args.model.replace(':', '_')}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    done = {json.loads(line)["task_id"] for line in out.open()} if out.exists() else set()
    llm = OllamaLLM(args.model)
    with out.open("a") as f:
        for p in problems:
            if p["task_id"] in done:
                continue
            trace = reflexion(llm, p["task_id"], p["prompt"], p["entry_point"], args.max_iters)
            hidden = [hidden_pass(code, p["test"], p["entry_point"]) for code in trace.implementations]
            row = {"task_id": p["task_id"], "base": hidden[0], "reflexion": hidden[-1], "hidden": hidden,
                   "internal_pass": trace.internal_pass, "tests": trace.tests, "reflections": trace.reflections,
                   "implementations": trace.implementations}
            f.write(json.dumps(row) + "\n")
            f.flush()
            print(f"  {p['task_id']:16} base {hidden[0]!s:5} reflexion {hidden[-1]!s:5} iters {len(hidden)}",
                  flush=True)
    summarize(out)


def summarize(path: Path):
    rows = [json.loads(line) for line in path.open()]
    n = len(rows)
    # the paper's table 2, on the first implementation: do the model's own tests agree with the hidden ones?
    first = [(r["internal_pass"][0] if r["internal_pass"] else True, r["hidden"][0]) for r in rows]
    table = {"tp": sum(t and h for t, h in first), "fn": sum(not t and h for t, h in first),
             "fp": sum(t and not h for t, h in first), "tn": sum(not t and not h for t, h in first)}
    summary = {"model": path.stem, "problems": n,
               "pass@1_base": sum(r["base"] for r in rows) / n,
               "pass@1_reflexion": sum(r["reflexion"] for r in rows) / n,
               "fixed_by_reflexion": sum(not r["base"] and r["reflexion"] for r in rows),
               "broken_by_reflexion": sum(r["base"] and not r["reflexion"] for r in rows),
               "mean_iterations": sum(len(r["hidden"]) for r in rows) / n,
               "own_tests_vs_hidden": {k: v / n for k, v in table.items()},
               "no_valid_tests": sum(not r["tests"] for r in rows)}
    Path("results/humaneval").mkdir(parents=True, exist_ok=True)
    Path(f"results/humaneval/{path.stem}.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="qwen3:4b-instruct")
    parser.add_argument("--max-iters", type=int, default=5)
    main(parser.parse_args())
