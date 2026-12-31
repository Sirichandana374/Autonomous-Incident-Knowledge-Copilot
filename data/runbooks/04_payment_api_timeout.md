# Payment API Upstream Timeout

Symptoms: HTTP 504 from `payment-api` calling external PSP. Verify circuit breaker state, increase upstream timeout to 15s temporarily, and inspect retry queue depth.
