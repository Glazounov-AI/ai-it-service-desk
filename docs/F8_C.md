# F8-C
- Explicit information reports are recognized in the pending information step before semantic generation. Questions and unrelated actions retain semantic processing.
- Registered → resolved unchanged: user retest passed.
- Operator selection indicator, stale save message clearing, busy state; client polling rejects stale responses after user actions.
- SessionError telemetry records HTTP status rather than implying SQLite failure; 404 may be expected for optional resources. No errors suppressed.
- QUALITY remains default; BALANCED cache is exact and session scoped. Existing cache tests retained. Real cache hit and browser acceptance pending.
- Optional generation prices already supported by P2. Set both SERVICE_DESK_SEMANTIC_INPUT_USD_PER_MILLION and SERVICE_DESK_SEMANTIC_OUTPUT_USD_PER_MILLION to verified profile rates in isolated compose only. No guessed rates; embedding costs excluded.
- No database migrations or production changes.
