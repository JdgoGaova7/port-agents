# Reflexion on HumanEval, with a 4B model on one GPU

164 problems, Python. Qwen3-4B-Instruct in Ollama (temperature 0). Base = the first implementation, one sample.
Reflexion = the authors' loop: the model writes up to 6 tests for itself (only those that parse), runs them, reflects
on failures in words, and tries again with one reflection in memory, up to 5 attempts. The hidden HumanEval tests only
score the final submission. `scripts/humaneval.py`.

| | pass@1 base | pass@1 Reflexion |
|---|---:|---:|
| GPT-4, in the paper | 0.80 | 0.91 |
| starchat-beta (16B), in the paper's appendix | 0.26 | 0.26 |
| **Qwen3-4B-Instruct, here** | **0.835** | **0.884** |

Reflexion fixed 10 problems and broke 2, with 1.6 attempts per problem on average.

**A 2025 4B model starts above the paper's GPT-4 and still gains five points from Reflexion.** The paper's appendix
said self-correction "emerges" only in large models, based on a 2023 16B model that didn't gain anything; a small
model trained more recently does correct itself.

How good are the tests it writes for itself (first implementation, the paper's table 2):

| own tests pass, solution correct | own tests fail, solution correct | own tests pass, solution wrong | own tests fail, solution wrong |
|---:|---:|---:|---:|
| 75.6% | 7.9% | 4.9% | 11.6% |

The dangerous cell is the third one, a wrong solution that passes its own tests and gets submitted: of the solutions
that pass their own tests, 6.1% are wrong here, against 1.4% for GPT-4 on HumanEval in the paper. 12 problems got no
valid tests at all.

**A measurement bug that would have flattered Reflexion:** when the model restates the signature it often drops the
prompt's `from typing import List`. Without the import header the authors' executor adds, my first run scored the base
at 32% on the first 22 problems and Reflexion "fixed" most of it, by adding imports after seeing the NameError. That run was discarded.
