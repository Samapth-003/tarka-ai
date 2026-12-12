# Measured local benchmarks

## Protocol

| Check | Result |
| --- | --- |
| Held-out routing, including abstention | 19/20 |
| Exact equations and bounded integer cases | 60/60 |
| Logical entailment, refutation and undetermined queries | 30/30 |
| Evidence checks preserving original references | 3/3 |
| Multi-step expected outcomes and hard constraint checks | 24/24 each |
| Recovery on intentionally misleading beam branches | 24/24 with fallback, 0/24 without |
| Serial median duration | 0.876 ms |
| Parallel median duration | 0.908 ms |
| Direct ranking only | 0.131 ms |

The 24 workflow runs repeat a grid of four spending caps and three weight settings twice. They share one task graph. The benchmark checks the expected layer order, selected set and cost cap. A correct unresolved tie or infeasible outcome counts as a correct task result. The graph deliberately leads width-one beam search into a dead end. Disabling recovery blocks the dependent step in every case. This measures that particular failure mode.

The direct ranker skips planning and route search and is a lower-work baseline. Serial and parallel task accuracy matched. There is no demonstrated advantage for multiple agents over an LLM. The local tools use zero model tokens and incur zero external usage charges. No provider was called.

Logic uses implication chains of varied lengths. Mathematics compares equations with exact fractions and integer optima with a brute-force reference. The routing task contains 16 requests and four out-of-scope prompts. The classifier declined “find a boolean implication”. No edits were made to tune the checkpoint to that test prompt.

Reproduce with `python benchmarks/evaluate.py`. See [machine-readable results](benchmarks/results.json). Latency is a local measurement and will vary. Python allocation tracking recorded 26,047 peak bytes for the profiled sample. This excludes interpreter and native process memory. AgentBench, GAIA and independent mathematics tasks were unavailable for these runs. No external leaderboard score is reported.
