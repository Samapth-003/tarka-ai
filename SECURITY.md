# Security boundaries

Run the optional service on loopback for one operator. Anyone with the shared token has the same permissions. Keep it out of repositories, terminal history and logs. Use the environment variable `TARKA_API_KEY`. The example environment file is a reference and is never loaded implicitly.

The service requires a key at startup, limits request bytes and input depth, validates allowed operations, and logs request IDs and response codes at INFO level. Configure the Python audit logger `tarka.audit` to retain those events. Request content and keys are excluded from these log messages. Host-level access controls and process limits remain the operator's responsibility.

No shell, arbitrary code, repository modification, payment, publication or network tool is registered. Evidence may influence decisions but cannot grant permissions. A timeout discards late results. It cannot forcibly terminate a running thread. Reports must come from an authenticated source. The consistency check is not a signature check. Protect local SQLite history and never accept a database path from an untrusted caller.

Before multi-user deployment add per-user authorization, rate limiting, isolated workers, secret rotation, transport protection and independent review. Do not expose this development server publicly. Report issues privately to the maintainer and redact credentials, customer text and raw traces.
