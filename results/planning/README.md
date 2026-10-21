# Who plans the berth: first come first served, the LLM, the LLM with Reflexion, CP-SAT

30 generated scenarios (8, 12 and 16 vessels, 10 seeds each) on an 800 m quay with 8 cranes, over three days.
Objective: weighted hours in port. `scripts/plan_benchmark.py`.

| vessels | CP-SAT | first come, first served (gap) | LLM alone, feasible plans | LLM + Reflexion (5 attempts), feasible plans |
|---:|---|---:|---:|---:|
| 8 | optimal 10/10, 0.03 s | +6.0% | 0/10 | 0/10 |
| 12 | optimal 10/10, 0.05 s | +15.1% | 0/10 | 0/10 |
| 16 | optimal 10/10, 0.4 s | +20.9% | 0/10 | 0/10 |

**The LLM never produced an executable plan**, alone or with Reflexion, in 30 scenarios. The evaluator here is better
than self-written tests: an exact verifier that lists every violated constraint in plain words. Reflexion does help,
just not enough:

| vessels | violations, first attempt | best attempt | seconds per scenario (LLM, CPU) |
|---:|---:|---:|---:|
| 8 | 6.8 | 4.0 | 250 |
| 12 | 12.6 | 8.4 | 408 |
| 16 | 21.3 | 16.4 | 420 |

The mistakes are the kind a solver never makes: ships that overlap in time and space, berthing before they arrive,
more cranes than a ship can take, ships placed past the end of the quay, ships left out. Fixing one often breaks
another, and the count plateaus.

**Lesson:** a small LLM is a poor optimizer for a combinatorial problem with interacting constraints, and verbal
self-correction doesn't change that. CP-SAT finds the proven optimum in under half a second.
