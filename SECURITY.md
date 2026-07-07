# Security

Distill processes sensitive production LLM logs. Please report vulnerabilities privately by opening a
GitHub security advisory or emailing the maintainers listed in the repository profile.

## Scope

- PII redaction failures.
- Secret leakage in logs, reports, exported datasets, or generated training configs.
- Path traversal or unsafe file writes.
- Provider upload behavior that sends data without explicit user intent.

Distill has no telemetry and does not phone home.
