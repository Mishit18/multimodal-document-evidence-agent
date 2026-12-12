# Experiment log

## Local numerical program generation

The initial zero-shot experiment used `qwen2.5:7b-instruct-q4_K_M`, BM25 top-20 evidence and a
restricted arithmetic-expression output contract. It generated executable, evidence-cited plans
for simple ratios, but only 2 of the first 20 locked FinQA cases matched the dataset annotations.
This configuration is rejected for acceptance reporting and its smoke output is intentionally not
committed. Likely next experiments are retrieval-selected demonstrations from the pinned training
split and a stronger planner. The locked targets have not been lowered.

The reusable experimental runner is `scripts/benchmark_program_generation.py`. Its reports are
explicitly marked `experimental_not_an_acceptance_artifact` until a full locked run passes.
