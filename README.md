# port-agents

**Berth planning for a container terminal, where the LLM talks to the operator and the solver decides.** A
reproduction of Reflexion with a small local model, then the question that matters for an agent in operations: does
a self-correcting LLM plan a quay well, or is it better used to translate what the operator asks into constraints for
an exact optimizer?

![Berth planning board](docs/board.jpg)

## The paper, and what I added

**Reflexion: Language Agents with Verbal Reinforcement Learning** (Shinn, Cassano, Gopinath, Narasimhan & Yao,
NeurIPS 2023, [arXiv:2303.11366](https://arxiv.org/abs/2303.11366)). An actor LLM attempts a task, an evaluator scores
it (for code: unit tests the model writes for itself), and a self-reflection step turns the failure into a lesson in
words that is kept in memory for the next attempt. On HumanEval, GPT-4 goes from 80% to 91% pass@1. In an appendix the
authors add that a small model (starchat-beta) doesn't improve at all: self-correction, they say, emerges with scale.

I reproduced the HumanEval experiment with a 4B model running locally (Qwen3-4B-Instruct in Ollama), then took the
idea to a real planning problem:

1. **Berth and quay crane allocation** (a standard operations-research problem at container terminals): vessels arrive
   over three days, each needs a stretch of an 800 m quay as long as the ship and some of the terminal's 8 cranes;
   more cranes, faster handling. The goal is to minimize weighted time in port. Instances are generated with a seed
   (8, 12 and 16 vessels, 10 each).
2. **Four planners on the same instances:** first come, first served (what a planner does by hand); the LLM alone; the
   LLM with Reflexion, where the evaluator is an exact verifier (every violated constraint, in words, and the cost);
   and OR-Tools CP-SAT, which finds the proven optimum in seconds.
3. **The LLM as the interface:** the operator writes "El Caribe viene con 6 horas de retraso, no muevan al Aurora", the
   LLM turns it into constraints, CP-SAT re-plans. 100 requests in English and Spanish, scored on exact understanding.

## What came out

**1. Reflexion reproduces, even small** ([results/humaneval](results/humaneval)). On HumanEval, Qwen3-4B goes from
83.5% to 88.4% pass@1 with Reflexion (GPT-4 in the paper: 80% to 91%). The paper's appendix found no gain with a small
2023 model; a 2025 4B model starts above the paper's GPT-4 and still corrects itself.

**2. As a planner, the LLM fails completely** ([results/planning](results/planning)). In 30 berth scenarios it never
produced an executable plan, alone or with Reflexion, even with an exact verifier explaining every violated constraint.
Reflexion cut the violations (from 6.8 to 4.0 per plan with 8 vessels) but never to zero.

| | feasible plans | cost vs. optimum | time |
|---|---:|---:|---:|
| CP-SAT | 30/30, all proven optimal | — | 0.03–0.4 s |
| first come, first served | 30/30 | +6% to +21% | instant |
| LLM alone | 0/30 | — | — |
| LLM + Reflexion (5 attempts) | 0/30 | — | 4–7 min |

**3. As the interface, it works** ([results/interface](results/interface)). On 100 operator requests in English and
Spanish it extracts exactly the right constraints 93% of the time, and CP-SAT turns them into the optimal plan in a
fraction of a second. Half of its first-round mistakes were additions ("arrives 10 hours late" means arrival + 10); having
it extract what was said and letting code do the arithmetic took those to zero.

**The LLM understands people; the solver decides.** Reflexion makes a small model a better coder, not an optimizer.

![What the LLM alone planned: overlaps, ships past the end of the quay, too many cranes](docs/llm_plan.jpg)

## How it works

```
operator request (EN/ES) ──> LLM (Qwen3-4B, JSON schema) ──> constraints ──┐
                                                                          ├─> CP-SAT ──> plan ──> berth board
instance (vessels, quay, cranes) ─────────────────────────────────────────┘
LLM planner ──> plan ──> verifier (violations in words, cost) ──> self-reflection ──> next attempt (Reflexion)
```

- **Domain** (`domain/berth.py`): plain Python. Feasibility is checked constraint by constraint and explained in
  sentences an operator (or an LLM) can act on: "V03 and V07 overlap: both use metres 300-420 between hours 41 and 46".
- **CP-SAT model** (`adapters/cpsat.py`): each vessel is a rectangle in time x quay that can't overlap another
  (`add_no_overlap_2d`), its duration depends on the cranes it gets (`add_element`), and crane use never exceeds the
  terminal's (`add_cumulative`). Operator requests become extra constraints: delays, fixed berths, quay zones, fewer
  cranes.
- **Reflexion for code** follows the authors' programming runs: self-generated tests (at most 6, kept only if they
  parse), self-reflection on failures, memory of one reflection, up to 5 attempts; generated code runs in an isolated
  interpreter with a timeout.
- **FastAPI** serves the instances, every planner's plan, and `/replan` from a request in words.
- **React berth board:** the classic berth plan (hours across, quay metres down, a rectangle per ship), crane use per
  hour against capacity, violations in red, and what the LLM understood from the request.
- **Kubernetes:** a Helm chart (API, board behind nginx, Traefik ingress) deployed on a local k3d cluster
  (`scripts/deploy_k3d.sh`); Ollama stays on the host, where the GPU is.
- **Jenkins:** lint, tests, web build, Helm lint, a quality gate (CP-SAT must return optimal plans the verifier
  accepts at the cost it claims; the interface must keep its accuracy), and the k3d deploy.

## Run it

```bash
uv sync --group bench
ollama pull qwen3:4b-instruct && ./run.sh ollama   # in another terminal
./run.sh humaneval           # Reflexion on HumanEval
./run.sh plans               # FCFS vs LLM vs LLM+Reflexion vs CP-SAT
./run.sh interface           # 100 operator requests
./run.sh api                 # http://localhost:8001
./run.sh web                 # http://localhost:5177
./run.sh k3d                 # or the whole thing on Kubernetes: http://localhost:8088
./run.sh test
```

## What didn't work, and what to keep in mind

- **My first HumanEval run flattered Reflexion.** Restating the signature, the model drops the prompt's
  `from typing import List`; without the import header the authors' executor prepends, the base scored 32% and
  Reflexion "fixed" it by adding imports after seeing the NameError. Caught at 22 problems, fixed, rerun from scratch.
- **LLM planning on CPU is slow** (4–7 minutes per scenario for five attempts), because the GPU was training another
  model; that is also why there are 30 scenarios and not hundreds. CP-SAT needs no GPU.
- **The interface benchmark moves about two points between backends** (89% on CPU, 91% on GPU, same model and
  prompts), so its headline number is a range, not a constant. The disappearance of arithmetic errors is the solid
  part.
- **What the interface still gets wrong:** idioms ("don't touch X's berth" missed three times), invented extra
  constraints, and a ship mistaken for another. In production, the parsed constraints should be shown to the operator
  for a one-click confirmation before re-planning, as the board does.
- **The instances are generated**, with ship classes and handling loads shaped after the literature, not taken from a
  real terminal's schedule.
- **In Kubernetes, nginx resolved the API's address once at start-up** and crashed if the cluster DNS wasn't ready; it
  now resolves at request time.

## Credits and licenses

- Project idea: number 6 in Maryam Miradi's video
  [*9 AI Agent Architectures You Must Build to Stand Out*](https://www.youtube.com/watch?v=NcnYOLoCmxU).
- Shinn, Cassano, Gopinath, Narasimhan & Yao, *Reflexion: Language Agents with Verbal Reinforcement Learning*,
  NeurIPS 2023. The programming prompts follow the authors' repository (github.com/noahshinn/reflexion, MIT).
- HumanEval: Chen et al., 2021 (OpenAI, MIT).
- Problem formulation after the berth allocation literature (e.g. Bierwirth & Meisel, *A survey of berth allocation
  and quay crane scheduling problems in container terminals*, EJOR 2010).
- Qwen3-4B-Instruct (Apache-2.0) via Ollama; OR-Tools (Apache-2.0).
- Code: MIT.
