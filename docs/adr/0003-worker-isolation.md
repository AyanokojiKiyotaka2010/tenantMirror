# 0003: Worker isolation
Status: proposed

Decision: non-root container, read-only root filesystem, temporary storage, no Docker socket, resource limits,
restricted network. Every outbound HTTP call goes through one guarded client.
No user scripts run until a separate sandbox exists.
Cost: script-based seeding is unavailable at first.
