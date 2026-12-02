# RAG integration package

Run `python scripts/build_rag_package.py <new-output.zip>` from the project. The exporter includes the existing retrieval profiles, Markdown knowledge base, system prompt and generation profile/prompt/schema. It excludes credentials and databases. Increment package_version in integration-manifest.json when publishing changed integration materials. Install using the RAG Assistant CLI; configure the existing client grants for it_service_desk and it_service_desk_classifier. The application API and business logic are unchanged.

Local acceptance passed: package export/install, coexistence with lab-demo, retrieval, generation, disable/re-enable and configuration restore. See F6A-P2.1_FINAL_REPORT.md and MIGRATION.md. Linux VPS acceptance pending.
