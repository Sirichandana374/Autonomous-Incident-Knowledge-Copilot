# Database Connection Pool Exhaustion

Symptoms: `OperationalError: connection pool exhausted` and HTTP 503. Inspect `pg_stat_activity` for idle-in-transaction connections. Increase PgBouncer `max_client_conn` or terminate stale queries > 30s.
