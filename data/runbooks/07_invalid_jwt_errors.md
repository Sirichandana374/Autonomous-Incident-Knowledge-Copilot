# Invalid JWT Token Errors

Symptoms: Spike in HTTP 401 `InvalidTokenError`. Verify NTP clock skew across nodes, check `JWT_SECRET_KEY` rotation window, and confirm token `type` claim.
