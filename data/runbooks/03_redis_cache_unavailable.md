# Redis Cache Unavailable

Symptoms: `RedisConnectionError: Error 111`. Check Redis memory usage (`INFO memory`), eviction policy (`allkeys-lru`), and pod readiness. Failover to replica if primary is unresponsive.
