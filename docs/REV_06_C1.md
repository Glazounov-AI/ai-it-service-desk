# REV-06-C1

Baseline: ab78be7 (Service Desk), 469e53b (RAG).

- SD-01: remove unreachable HTTP status branches; preserve existing mappings.
- SD-02: preserve active case on explicit new issue, including clarification and same-category pending actions. Conflicting category before actions asks for clarification.
- SD-03: reuse standalone explicit error-code reports for a later error-recording step, with original evidence ID; historical code is not confirmation of current error. Other fact types and general procedure refactoring remain outside this patch.

No database schema, API, RAG source, prompt or production changes. Offline tests only; live semantic classification and browser scenarios remain to be accepted.
