# High CPU Usage in Backend Services

Symptoms: CPU > 90% and elevated p99 latency. Capture `py-spy` flamegraph, check for regex backtracking or unindexed full-table scans, and scale HPA replicas.
