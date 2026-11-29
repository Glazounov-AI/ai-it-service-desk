# F5C.1 — access control

Protected mode is enabled by a nonempty credential file path. Missing or invalid configured file fails startup. Empty path preserves local legacy mode; never expose that mode publicly. Store only SHA-256 digests of randomly generated 256-bit tokens in the file, outside Git. Restart to revoke or change grants. HTTPS required before external access. No SSO, password login, distributed rate limiter or token expiry in this MVP.

SERVICE_DESK_USERS_FILE: JSON array of objects with id and sha256. Authorization: Bearer token. Server overrides submitted user_id. Every session path checks ownership; foreign sessions return 404. Existing sessions retain their original owner IDs; use a fresh database or explicitly audit and migrate old owners before enabling protected mode. Browser token lives only in JS memory, not persistent storage. Reload requires login again. Health and static UI remain public.

## Final acceptance

Local regression reported by the user: RAG 110/110, Service Desk 211/211 before D38 correction. HTTP report dated 2026-11-28: 46/46 recorded checks passed (RAG 16, Service Desk 30), no test token found in recorded response bodies. S24 was omitted due to a PowerShell empty-array serialization error; user confirmed successful direct retest. UI: seven checks explicitly passed; subsequent user confirmation was general, without detailed browser-storage output. Offline report was not supplied; detailed offline acceptance remains unverified from artifacts.

Protected mode confirmed profile/operation grants, owner override, cross-user session/history/case/draft denial, integrated classification and targeted consultation. Local VPN 82 ms, admin escalation 95 ms, targeted Outlook consultation 13248 ms, maximum recorded 15035 ms. Single measurements, not load or p95 evidence.

D38: access middleware returned before tracing middleware executed. Register tracing after access middleware so it wraps early 401/404 responses. Regression covers valid request IDs, generated IDs, access denial and no-store headers. Local live retest after patch pending. Preliminary Service Desk suite: 212 passed in patch preparation environment.

D24 addressed for tested protected-mode routes. Public deployment remains gated on HTTPS, secure configuration, existing owner migration/audit, and F5C.2/F5C.3 acceptance. No production security guarantee.
