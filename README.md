# TARKA AI · 0.3.0

Plans and runs bounded tasks with typed tools, exact solvers, evidence checks and decision ranking. Inspect which constraints ruled out an option and when a weight change would switch the result.

## Run in VS Code

Extract the folder and open it in VS Code. Select Python 3.12 or newer. On Windows double-click **demo.cmd** or run these PowerShell commands.

```powershell
py -3 scripts/demo.py
.\run.cmd solve examples/task.json --output result.json
```

The demo computes an INR 8,000 cap and retries a failed route with A*. It excludes Cedar, ranks Aster above Birch, and shows when a change in weights reverses the choice. Change the inputs in [the example](examples/task.json) and run the command again. Sample companies and .example sources are fictional. The demo runs offline with no key or packages.

On Linux or macOS use `python3 scripts/demo.py` and `PYTHONPATH=src python3 -m tarka solve examples/task.json -o result.json`. The default `run.cmd` command also retains the [original v1 workflow](docs/legacy-v1.md).

## Python SDK

From the repository root install the project into a virtual environment. The core has no runtime dependencies beyond Python. The bundled model is installed with it.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
```

Select the virtual environment in VS Code, then run the example from the repository root.

```python
import json
from pathlib import Path
from tarka import solve

data = json.loads(Path("examples/task.json").read_text(encoding="utf-8"))
result = solve(data)
print(result["status"])
```

A local classifier can route one objective to an allowed tool. A multi-step job uses a structured task graph. Deterministic roles perform the calculations and checks. [Design, algorithms and data contracts](docs/architecture.md) · [Test report](TEST_REPORT.md) · [Benchmarks](BENCHMARKS.md) · [Limitations](KNOWN_ISSUES.md)

## Optional local API

Run these commands from the project in PowerShell. The optional installation needs a package index. The generated key is valid for this server process. Keep it private.

```powershell
.\.venv\Scripts\python.exe -m pip install -c constraints-api.txt ".[api]"
$env:TARKA_API_KEY = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
.\.venv\Scripts\python.exe -m uvicorn tarka.api:create_app --factory --host 127.0.0.1 --port 8012
```

Use the same key in your client environment. To test both sides without managing keys, run `python scripts/api_check.py` in the environment with the API extra. It starts a temporary loopback service and shuts it down.

```powershell
$headers = @{Authorization = "Bearer $env:TARKA_API_KEY"}
Invoke-RestMethod http://127.0.0.1:8012/v2/capabilities -Headers $headers
Invoke-RestMethod http://127.0.0.1:8012/v2/solve -Method Post -Headers $headers -ContentType "application/json" -Body (Get-Content examples/task.json -Raw)
```

The API supports one local operator. GET capabilities reports available actions. POST accepts the same inline JSON as the v2 SDK. Requests need bearer authorization and application/json for POST. Errors use 401 for missing credentials, 404 for unknown paths, 413 above 256 KiB, 415 for unsupported content types and 422 for invalid input or limits. Job failures may appear inside a 200 response. The API accepts no file paths for execution. Capture the request ID for diagnostics. See [security boundaries](SECURITY.md).

## Reproduce the checks

Use a Python 3.12+ environment and run the following inside the repository. API tests skip if the optional dependencies are missing. The benchmark uses its own fixtures. Training is optional.

```powershell
$env:PYTHONPATH = (Resolve-Path .\src).Path
python -m unittest discover -s tests -v
python scripts/coverage.py
python benchmarks/evaluate.py
```

Run `python scripts/train.py` to rebuild the model from local train and development data. This overwrites the local checkpoint. Keep the shipped copy for comparisons. For editable source development use `python -m pip install -e .`.

## Four-engine integration

Arrange the extracted folders `drishti-ai`, `smriti-ai`, `pramaan-ai` and `tarka-ai` side by side or install their four wheels in a single environment. Run `python scripts/interoperability.py`. Override any folder with `--drishti`, `--smriti`, `--pramaan` or `--tarka`. Use only trusted local project directories.

DRISHTI extracts passages and the original publication timestamp from a local HTML file. SMRITI retrieves a second source. PRAMAAN checks three claims. TARKA rejects the option below the availability threshold. SMRITI then persists the decision in a temporary database and checks the reloaded JSON. The expected output is in [the integration capture](benchmarks/interoperability.json). Standalone use has no dependency on the other repositories.

## Docker and troubleshooting

The Dockerfile is supplied for local testing. With the key set in your environment, run these commands.

```powershell
docker build -t tarka-ai:0.3.0 .
docker run --rm -e TARKA_API_KEY -p 127.0.0.1:8012:8000 tarka-ai:0.3.0
```

If imports fail, select the interpreter where the project was installed, or use the source launcher. If port 8012 is busy, change both port references. With no package index the core demo still works. SQLite history creates its table automatically. Back up stored runs before changing schemas.

## Source history

The release ZIP also carries `repository.bundle`, a local Git bundle with the original 0.2.0 snapshot and separate 0.3.0 commits, and a prebuilt wheel under `dist/`. Neither file is stored in the GitHub repository. With the ZIP, run `git clone repository.bundle ../tarka-history` to inspect history, or install the wheel offline with `python -m pip install --no-index dist/tarka_ai-0.3.0-py3-none-any.whl`.
