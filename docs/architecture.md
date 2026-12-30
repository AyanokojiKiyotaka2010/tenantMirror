# Architecture

## Planes

```mermaid
flowchart LR
  subgraph Control
    Web[Next.js web] --> API[FastAPI]
    CLI --> API
    API --> DB[(PostgreSQL)]
  end
  API -->|job| Q[(Redis streams)]
  Q --> W
  subgraph Execution
    W[Worker] --> G[Request guard]
  end
  W -->|events and evidence, scoped token| API
  G -->|allowlisted hosts only| T[Target app and adapters]
```

### What the worker may reach
| Destination | Access |
|---|---|
| Job stream in Redis | consume and acknowledge only (Redis ACL) |
| Internal ingest API | append events and evidence for its own execution |
| Target hosts | only those in the execution's allowlist |
| Target adapters | read-only or synthetic-fixture credentials for that environment |
| Control database, host filesystem, Docker socket | none |

A job carries a configuration snapshot and secret *references*, never raw credentials.
The worker resolves only the references listed for its execution.

The target's Redis, database and storage are separate instances from Tenant Mirror's own.

## Folders
```
apps/{web,api,worker,cli}
packages/{core,adapters}
demo/        secure and vulnerable sample SaaS
infra/       Compose, CI helpers
docs/
```
`packages/core` holds the tenancy model, policies and classification. It does no I/O,
so verdicts are deterministic and unit-testable.

## Build dependency graph
```mermaid
flowchart TD
  F[1 Foundation] --> M[2 Tenancy model]
  M --> A[3 Auth, discovery, request guard]
  A --> S[4 Synthetic data and cleanup]
  S --> E[5 Isolation engine and evidence]
  A --> D[Demo app track]
  D --> E
  E --> I[6 Adapters]
  I --> X[7 Advanced experiments]
  E --> R[8 Findings and reports]
  R --> U[9 Complete interface]
  X --> U
  R --> C[10 CLI and CI]
  X --> C
  U --> H[11 Hardening]
  C --> H
```

## Technical risks
| Risk | Effect | Mitigation |
|---|---|---|
| Requests escape the allowlist (redirects, DNS rebinding) | Testing an unauthorized system | One guarded HTTP client, resolved-IP checks, network policy |
| Marker reflected from the attacker's own input | False violation | Require markers the actor never sent, verify with the owner |
| Delayed side effects | False "blocked" | Configurable settle window; inconclusive if unverifiable |
| Cleanup deletes the wrong record | Data loss | Ledger by execution ID; verify ownership first |
| Timing-dependent tests | Flaky results | Barriers and explicit synchronization points in the demo |
| Secrets in evidence | Credential leak | Redact before persistence, test with canary secrets |
| Scope size | Unfinished product | Thin end-to-end slice first (Phase 5a), then widen |
