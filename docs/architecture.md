# Decision runtime and v2 contract

## Objective

Make bounded decisions from explicit goals, mathematical inputs, dependencies and evidence. The tools are deterministic local functions. The classifier can select a single tool. More complex plans use explicitly supplied steps.

```mermaid
flowchart TD
  A["Goal and typed arguments"] --> B["Select a tool or expand a plan"]
  B --> C["Check dependencies and budgets"]
  C --> D["Run independent steps"]
  D --> E["Check status and evidence"]
  E --> F["Reschedule unresolved search with A*"]
  F --> G["Validate constraints"]
  E --> G
  G --> H["Rank feasible choices and test weights"]
  H --> I["Return trace and optional local history"]
```

## Request and result

Use `solve(task)`, `tarka solve task.json` or POST `/v2/solve`. Supply an `objective` and either `arguments` for one classified request or `steps` for an explicit plan. See [single task](../examples/automatic.json) and [multi-step example](../examples/task.json). Strings inside evidence remain data.

A step has `id`, `tool`, `args`, optional `after` IDs and optional `fallback` of `astar` for search. A group has `label` and nested `steps`. Scalar references such as `{"$ref":"limit","field":"x"}` introduce dependencies automatically. All IDs must be unique. The planner rejects cycles, unknown tools and unknown steps before execution. The registry maps each approved tool to a deterministic role. The scheduler runs topological layers, skipping steps that depend on blocked, ambiguous, failed or cancelled work.

A budget supports `workers` (1–4), `calls` (1–48 including a reserved retry), `timeout_ms` (1–30,000), `tokens` and `cost`. There are at most 24 leaf nodes. Text generation and external billing are disabled, so actual token use and external cost are zero. Wall time and call counts appear in `resources`. In Python, pass a `threading.Event` as `cancel`. Cancellation and timeouts discard late results. A running Python function may finish in the worker. Do not use this as process isolation.

Inspect `task_id`, `objective`, `dependencies`, `layers`, `constraints`, `trace`, `terminal_steps`, `errors` and `resources`. A successful HTTP response may still report a failed task. Step results carry mathematical status, decisions, rationale, eligibility, evidence, assumptions and sensitivity where relevant. A tie or an unresolved dependency needs review. A failed requirement blocks the affected candidate. Infeasibility is a solver result and is distinct from invalid input.

## Allowed tools

Use JSON integers or exact strings such as `"0.02"` and `"3/7"`. Floating JSON numbers are rejected for mathematical operands.

| Tool | Inputs and semantics |
| --- | --- |
| equation | Solve ax+b=c from `a,b,c`. Verify by substitution. Return underdetermined or infeasible on degenerate lines. |
| arithmetic | `op` is sum, product or ratio. `values` is a list of up to 32 values. A ratio needs exactly two. |
| logic | `clauses` is a list of disjunctions, e.g. `[["P"],["!P","Q"]]`. Supply a literal `query`. Up to 10 variables. Return truth-table witnesses. |
| optimize | `objective` coefficients, `bounds` pairs and `constraints` of the form `{"coefficients":[2,1],"max":7}`. Each inequality is ≤. Use `sense` of min or max. Integer enumeration allows 10,000 assignments and 6 variables. The feasible mode stops at the first solution. Bounded linear mode enumerates vertices up to 3 variables. |
| search | `start`, `goal`, directed `edges` as [from,to,cost]. Choose bfs, dfs, astar, beam or mcts. Costs must be nonnegative. The default A* heuristic is zero. An optional node-to-estimate map must be consistent and zero at the goal. Only A* certifies minimum cost. The beam variant prunes a global frontier. MCTS uses seeded UCT with inverse cost reward on simple paths. |
| bayes | `prior`, `likelihood` and `alternative` describe P(H), P(E given H) and P(E given the complement). Zero marginal probability leaves the result unresolved. |
| verify | Provide `report` and `requirements`, each with `claim_id`, `subject` and optional exact `expected` fields. The gate checks PRAMAAN v1 measured citations or v2 consistency. |
| rank | Each criterion has an ID, a positive weight, min or max direction and optional hard bounds. Options provide a unique ID, matching scores, optional subject and required claim IDs or objects. Supply `report` when evidence is required. |

## Ranking and uncertainty

Hard bounds and evidence gates run first. A pending option prevents a final selection. Within the eligible set each criterion uses min–max utility, with inverse direction for costs. Constant columns contribute the same utility to all candidates. Divide total weighted utility by the sum of weights. The report includes all non-dominated candidates, normalized scores and the leaders when each weight is separately halved or doubled. This is a local sensitivity test. User scores and report provenance remain assumptions.

```python
from tarka import solve, History
task = {"objective":"Find x", "steps":[
    {"id":"limit","tool":"equation","args":{"a":12,"b":0,"c":96000}}]}
history = History("runs.sqlite3", "course-demo")
report = solve(task, history=history)
assert report["trace"][0]["result"]["x"] == "8000"
fresh = history.replay(report["task_id"], {
    "objective":"Find x","inputs":{"limit":{"a":12,"b":0,"c":72000}}})
assert fresh["trace"][0]["result"]["x"] == "6000"
```

SQLite creates its local table on first use. Replaying a flat plan requires fresh inputs for every step. Stored outcomes are never used as new evidence. Namespaces scope lookups. Keep files private because traces contain supplied inputs. The API never accepts a history path. The interoperability example stores an audited run separately in SMRITI.

## Routing

A multinomial Naive Bayes classifier learns eight tool names from 48 short labeled examples. The train script fits word probabilities with additive smoothing of 0.35 and selects an abstention margin on ten development prompts. Its margin is a difference between log scores. It does not extract numeric constraints, generate code or grant permissions. For ambiguous prompts supply explicit steps.
