# Filing comparison benchmark

The deterministic comparison engine was evaluated on 40 locked directional cases: 20 risks added
to a later filing and 20 risks removed from it. The suite verifies change direction, section,
evidence ID and matched risk term while retaining an unchanged control sentence in both periods.

| Cases | Added | Removed | Accuracy |
|---:|---:|---:|---:|
| 40 | 20 | 20 | 1.000 |

The machine-readable artifact is `reports/comparison_benchmark.json`. This controlled benchmark
verifies deterministic change detection; it does not claim that every real filing sentence can be
semantically aligned across arbitrary formatting changes.
