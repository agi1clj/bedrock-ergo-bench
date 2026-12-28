# RB-DB-03 PostgreSQL primary failover

Use only when the primary is down or unreachable: no checkpoints, no accepted connections, replica lag grows without limit.

A failover drops in-flight transactions and needs approval from the database owner. Never run it for a connection or pool problem.
