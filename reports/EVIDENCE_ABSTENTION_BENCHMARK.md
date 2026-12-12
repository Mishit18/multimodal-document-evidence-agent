# Evidence abstention benchmark

MiniLM top-result cosine similarity was tested as an abstention confidence score using an
alternating 160-case calibration / 160-case held-out split of the locked-v2 suite.

No calibration threshold reached 0.95 precision while answering at least ten cases. The best
calibration point reached 0.9231 precision on 13 cases; its fixed threshold answered only eight
held-out cases (5% coverage) at 0.875 precision. The strategy is rejected and is not deployed.

The full scores and split are in `reports/evidence_abstention_benchmark.json`.
