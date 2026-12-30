# 0001: Modular monorepo
Status: proposed

Decision: one repository, separate apps for web, API, worker and CLI; shared Python packages for core logic.
Why: CLI and web must use one engine, and changes stay atomic.
Cost: CI must handle both Python and Node.
