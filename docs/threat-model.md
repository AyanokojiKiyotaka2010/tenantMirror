# Threat model (initial)

## Assets
Target credentials, evidence, control-plane data, the targets themselves.

| Threat | Control | Phase |
|---|---|---|
| Operator points the tool at a system they do not own | Explicit registration, authorization confirmation, host allowlist, production disabled | 2, 3 |
| Malicious OpenAPI file or target response | Size and depth limits, no remote $ref fetching by default, output encoding | 3 |
| SSRF through redirects, DNS or metadata addresses | Guarded client; deny link-local; private ranges only if allowlisted | 3 |
| Token leakage through logs or exports | Secret references, redaction before write | 3, 5 |
| Cross-workspace access inside Tenant Mirror | Workspace checks on every query, negative tests | 2 |
| Compromised worker | No control database access, scoped ingest token, non-root, resource limits | 1, 5, 11 |
| Evidence tampering | Append-only records with content hashes, audited redaction | 5, 8 |
| Runaway traffic | Request, concurrency and time limits | 3 |

Limits: the authorization confirmation is a statement by the operator. The tool cannot verify ownership.
Content hashes detect alteration but do not stop someone with full database access.
