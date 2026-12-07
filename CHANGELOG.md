# Changelog

## [Unreleased] — target 1.1.0

- Managed diagnostics, separate RAG integration, local approved procedures and protected service API.
- Automatic public browser sessions, internal ticket registration, password-protected operator workspace, polling and request deduplication.
- VPS deployment, HTTPS, trusted proxy, automated cold backup and isolated restore.
- F6D acceptance: 261 tests, 18 browser checks, 13 Nginx checks, 5 deduplication checks, 6 restored SQLite databases.
- Consolidated current documentation; historical reports retained in Git and indexed in docs/archive.
- Final release tag and CI pending.

## [1.0.0] - 2026-10-01

### Added

- Full 20-scenario baseline functional test suite
- Two pre-v1.0 regression scenarios, bringing the total test suite to 22 scenarios
- Prompt regression testing and citation behavior investigation
- Documented baseline evaluation results
- `KB-016` troubleshooting procedure for computer startup failures
- Structured ticket draft generation for escalated requests
- User guide, Knowledge Base maintenance guide, and example dialogues

### Changed

- System Prompt updated to version 0.2
- Knowledge Base updated to version 0.2 with 16 troubleshooting articles
- Project positioning changed from course-oriented MVP to professional AI IT Service Desk prototype
- Project documentation hardened and synchronized
- Knowledge Base coverage reviewed against the routing taxonomy
- Development roadmap updated to separate the first stable release scope from future development
- Project development stage advanced from Validated Prototype to First Stable Release

### Validated

- 22 of 22 defined scenarios executed
- 21 scenarios passed and 1 passed with issues
- Functional pass rate: 100%
- Average recorded score: 98.5%
- Structured ticket draft behavior validated
- `HARDWARE / PC_START` troubleshooting and escalation validated

## [0.5.0] - 2026-09-29

### Added

- Initial IT support Knowledge Base
- Markdown Knowledge Base for LLM testing
- IT request routing table
- Markdown routing table for LLM testing
- Initial system prompt
- Technical terminology rules
- IT assistant test scenarios
- Assistant evaluation framework

### Changed

- Project status updated from Project Foundation to Working Prototype
- Repository structure updated with LLM-ready Markdown knowledge files

## [0.1.0] - 2026-09-29

### Added

- Initial repository structure
- Project architecture
- Initial IT request taxonomy
- Documentation structure
- Course MVP and Portfolio Edition roadmap
