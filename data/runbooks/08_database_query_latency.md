# Database Query Latency

Symptoms: Slow API responses (> 2s) on `/incidents` or `/search`. Run `EXPLAIN ANALYZE` on `document_chunks` and `incidents`, verify HNSW vector index and GIN `tsv` index usage.
