# GHCR

CI publishes the tested runtime image from the same job, after regression, smoke and JUnit upload succeed. Pushes to feature/vps-deployment, main and v-prefixed tags are eligible; PR and manual runs validate only. Release tags must match vMAJOR.MINOR.PATCH. Image: ghcr.io/glazounov-ai/ai-it-service-desk. Architecture linux/amd64. SHA tag uses full commit SHA; release tag points to the same digest. Tags are mutable in GHCR; deploy by digest for immutability. No latest tag, no VPS deployment. GITHUB_TOKEN packages:write is required; existing packages may need repository access granted. Check package visibility before deployment. Delivery artifact retains image.txt and, for Service Desk, integration ZIP and SHA256 for 90 days. Integration package version 1.0.0 is independent of application version; identify intermediate builds by commit artifact and checksum. GitHub Release assets for v1.1.0 are not yet confirmed. Existing dependency ranges remain unchanged.


Current production uses the locally built F6D image; do not substitute a historical GHCR digest. Deploy the final release only after CI and digest verification.
