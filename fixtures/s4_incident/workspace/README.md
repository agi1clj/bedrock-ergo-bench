# shop platform (synthetic)

Request path: ingress -> checkout-api (4 pods) -> pgbouncer -> db-primary (PostgreSQL, one replica).
checkout-api also calls payment-gateway and cache.

- `repo/` holds the service and deploy configuration as it is now.
- `runbooks/` holds the operations runbooks.
- `logs/` holds the logs of 2026-11-18, 13:00 to 15:00 UTC, one file per component.
- The `ops` tool gives read-only access to the incident ticket, the change log and service status.
