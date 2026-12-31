# Auth API Specification

Endpoints: `POST /api/v1/auth/login`, `POST /api/v1/auth/register`, `POST /api/v1/auth/refresh`. Returns `access_token` (30m) and `refresh_token` (7d). Requires Redis for rate limiting.
