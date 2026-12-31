# API Rate-Limit Failures (HTTP 429)

Symptoms: Legitimate tenants receiving HTTP 429. Inspect Redis `ratelimit:*` keys, verify `X-Forwarded-For` header forwarding in Nginx, and adjust per-tier quota.
