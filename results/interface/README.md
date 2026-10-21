# The LLM as the interface

100 operator requests over 10 scenarios, half in English and half in Spanish, one or two asks each (delays, "not
before hour H", keep a berth, a quay zone, fewer cranes), referring to ships by name. Scored on whether the extracted
constraints are exactly right. `scripts/interface_benchmark.py`; Qwen3-4B-Instruct, JSON schema output.

| mode | exact | English | Spanish | arithmetic mistakes |
|---|---:|---:|---:|---:|
| the LLM computes each start hour (arrival + delay) | 91% | 92% | 90% | 5 |
| **the LLM extracts what was said, code adds** | **93%** | 92% | **94%** | **0** |

(GPU runs. The first, CPU run of the first mode scored 89%: the same model on another backend moves by about two
points, so the difference in the headline number is within that noise. The disappearance of arithmetic errors is not.)

**What still goes wrong** (7 of 100 with code doing the arithmetic): the idiom "don't touch X's berth" missed three
times, two invented constraints (an extra delay, a whole-quay zone), one extra ship kept, and one ship confused with
another.

And when it is right, the plan is right: CP-SAT turns the constraints into the optimal plan in a fraction of a second.
That is the split this project argues for: **the LLM understands people, the solver decides.**
