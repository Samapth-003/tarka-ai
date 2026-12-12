# Engineering decisions

The v1 CLI and SDK stay available so existing SIDE C1 workflows can use saved files. A v2 request adds richer inputs without overloading v1 fields. Python 3.12 provides the local CPU implementation. JSON checkpoints avoid executable model serialization.

A local classifier can route one objective to an allowed tool. A multi-step job uses a structured task graph. Deterministic roles perform the calculations and checks.

The repository retains the MIT grant in LICENSE. Installed direct dependency metadata lists FastAPI and setuptools under MIT, Uvicorn and HTTPX under BSD-3-Clause. The classifier uses the Python standard library. Optional dependencies are installed separately. Review their full distribution notices before redistributing a built environment. No external benchmark dataset or third-party model weights are included.
