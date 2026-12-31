# Authentication API HTTP 500 Runbook

When `/api/v1/login` returns HTTP 500, check Redis session connectivity (`redis-cli ping`). Verify `JWT_SECRET_KEY` consistency across auth-api pods. Restart `auth-api` only after confirming Redis is healthy.
