# CI

Workflow `.github/workflows/ci.yml` runs on push, pull request and manual dispatch. Runtime image is built using the existing Dockerfile (Python 3.14.4); a separate test image adds test dependencies. Tests and runtime smoke execute with Docker network `none` (loopback remains available). No production credentials or volumes are used. RAG smoke uses a synthetic local provider; it does not evaluate answer quality. Service Desk smoke uses local diagnostics. JUnit XML is retained for 14 days.

Local Linux/Git Bash: `docker build -t project-ci:runtime .`, `docker build -f scripts/ci/Dockerfile.test -t project-ci:test .`, `bash scripts/ci/regression.sh`. Run the smoke command from the workflow. Use a clean checkout, not a directory with local secrets.

CI publishes eligible tested images as described in GHCR.md; no automatic VPS deployment. Acceptance: full regression, successful runtime build and smoke in both repositories.


JUnit is copied from the test container before removal; test exit code controls workflow result. Missing reports fail artifact upload.
