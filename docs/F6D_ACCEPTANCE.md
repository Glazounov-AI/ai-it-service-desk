# F6D integration acceptance (candidate)

Apply after A, B, C. Python 3.14.4 remains target. Existing service credentials and RAG unchanged. SQLite additive schema. New tests exercise cookie issuance, CSRF, ownership, idempotent registration, operator transitions, audit, revocation, restart and case limits.

Production: configure SERVICE_DESK_PUBLIC_ACCESS=true, SERVICE_DESK_PUBLIC_ORIGIN=https://<actual-host>, SERVICE_DESK_OPERATOR_TOKEN_SHA256=<sha256 of a strong independent random token> in the server-only env file. Keep service users configured. Single worker. TLS reverse proxy, no public direct backend port. Never commit tokens. IP issuance limits currently use ASGI peer address; validate proxy configuration before enabling. Operator comments are visible to the client; do not enter internal secrets. Logout/expiry permanently loses anonymous access; no cross-device recovery. Notifications and client replies to operator questions are not implemented. Do not mark D63–D65 closed until actual acceptance and audit wording confirmed.

Before deployment: run full pytest and CI; verify actual browser bootstrap, history selection, registration and operator status/comment visibility; verify two isolated browsers; check HTTPS and cookie flags; verify service bearer regression. Back up SQLite using SQLite online backup or stopped application and verify restore; record current image digest and configuration; deploy candidate to staging first. Verify rollback with backup in staging before production. Do not overwrite live DB with test data.

Record functional outcomes: resolved diagnostic scenarios, successful registrations, specialist-visible registered tickets, successful status/result visibility, and failures. No production metrics claimed yet.
