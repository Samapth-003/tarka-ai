# TARKA AI

TARKA compares options against evidence from a PRAMAAN v1 report. Four
deterministic roles validate the plan, review verdicts, flag evidence gaps,
and produce a decision. The sample runs on Python 3.12+ with a bundled report.

## Quick start

In PowerShell or the VS Code terminal on Windows, run:

```powershell
.\run.cmd
.\run.cmd examples\decision.json examples\verdicts.json --output decision-report.json
.\run.cmd examples\decision.json examples\verdicts.json --format markdown --output decision-report.md
```

On Linux or macOS, run:

```sh
PYTHONPATH=src python3 -m tarka examples/decision.json examples/verdicts.json
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

For the Windows test command, set `$env:PYTHONPATH = (Resolve-Path .\src).Path`
and run `py -3 -m unittest discover -s tests -v`.

## Input and output

The first JSON file contains a `question` and an array of `options`. Each
option has a unique `id`, a `label`, and a `criteria` array. Each criterion
has a `label`, a `claim_id`, and a Boolean `required` field. Optional
criteria may set an integer `weight` from 1 to 100, defaulting to 1. Use the
same optional criterion labels and weights across viable options. Labels are
compared after normalizing case and whitespace.

The second file is the matching PRAMAAN verdict report. The bundled report
lets the demo run independently. For custom comparisons, regenerate the
verdict report from your claims and sources. TARKA checks that reported
citation relations match the numeric claim whenever the citation includes an
observed value.

| Role | Output |
| --- | --- |
| Planner | Validated options and criteria |
| Evidence reviewer | Matching claim, verdict, and citations for each criterion |
| Critic | Eligibility and the range of possible optional scores |
| Synthesizer | Decision status, selected option IDs, and a rationale |

A contradicted requirement blocks an option. A conflicting, missing, or
insufficient verdict on a requirement leaves it pending. Optional scores use
the total possible weight as the denominator. Supported criteria count toward
the minimum score. Unresolved criteria can raise the maximum score. Options
with zero optional criteria have a score of zero.

TARKA selects an eligible option if no viable rival can tie or beat its
minimum score. Fully resolved eligible ties are reported explicitly. A
mismatched optional scoring rubric yields `incomparable_options`. The
`evidence_queue` lists unresolved criteria on viable options, with required
items first and optional items ordered by weight. The output remains a v1
report, and Markdown export presents the same results as a readable summary.

The caller supplies the decision criteria and the trusted PRAMAAN report.
TARKA uses local rules for all four roles.

## Python SDK

```python
from tarka import deliberate

report = deliberate(decision, verdict_report)
```

For package development, create a virtual environment, select its interpreter
in VS Code, and run `python -m pip install -e .`. The installed `tarka`
command takes the same arguments as `python -m tarka`.
