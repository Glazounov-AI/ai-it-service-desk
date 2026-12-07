# История разработки (закрытый архив)
Не является эксплуатационной инструкцией. Полные первичные отчёты и отменённые решения доступны в Git на коммите `541cef643df1153cc535e67402990b85e40e786f`. Например: `git show 541cef6:docs/F5_FINAL_REPORT.md`.

- F2: интеграция отдельного RAG Assistant.
- F3–F4: FastAPI, SQLite, управляемая диагностика, классификация, маршрутизация, черновики, типизированные действия.
- F5: трассировка, локальные процедуры, retrieval-only, защита доступа, оценка качества и производительности. D24 и D38 закрыты в проверенном объёме. D50–D56 закрыты в контрольных сценариях, не для произвольной генерации.
- F6A: Compose, независимые пакеты интеграции, CI/GHCR, локальное резервирование и откат. D57/D58 закрыты локально; D59 исправлен и проверен на исходном Outlook-сценарии. 255 тестов SD и 117 RAG — отдельные прогоны.
- F6D: публичные сессии, регистрация заявок, оператор, polling, дедупликация, VPS и внешняя приёмка. См. действующий итоговый отчёт.
- Историческое предложение версии v2.0.0 заменено решением о v1.1.0 для текущего релиза; тег ещё не создан.

## Индекс первичных материалов в Git
- `docs/F2-integration.md`
- `docs/F3.3.md`
- `docs/F3.4.2-4.md`
- `docs/F3.4.4-final.md`
- `docs/F3.4.5-6-final.md`
- `docs/F3.4.5-6.md`
- `docs/F3.4.7.md`
- `docs/F3.5-A.md`
- `docs/F3.5-B.md`
- `docs/F3.5-C-final.md`
- `docs/F3.6-A.md`
- `docs/F3.6-BC.md`
- `docs/F3.6-final.md`
- `docs/F3.7-A.md`
- `docs/F3.7-final.md`
- `docs/F3_ARCHITECTURE.md`
- `docs/F4-final.md`
- `docs/F4A.1.md`
- `docs/F4A.md`
- `docs/F4B.1.md`
- `docs/F4B.md`
- `docs/F4C.md`
- `docs/F5A-final.md`
- `docs/F5A.md`
- `docs/F5B.2-final.md`
- `docs/F5B.2.md`
- `docs/F5C.1.md`
- `docs/F5C.2-R2.md`
- `docs/F5C.2-R3.md`
- `docs/F5C.2-R4.md`
- `docs/F5C.2-R5.md`
- `docs/F5C.2.md`
- `docs/F5C.2_FINAL_DECISION.md`
- `docs/F5C.2_FINAL_REPORT.md`
- `docs/F5C.3_CLOSE.md`
- `docs/F5C.3_TEST_PLAN.md`
- `docs/F5C.3_TEST_RESULTS.md`
- `docs/F5_FINAL_REPORT.md`
- `docs/F6A-P1_FINAL_REPORT.md`
- `docs/F6A-P2.1_FINAL_REPORT.md`
- `docs/F6A-P2_FINAL_REPORT.md`
- `docs/F6A-P3.3_FINAL_REPORT.md`
- `docs/F6A_FINAL_REPORT.md`
- `docs/F6D_A.md`
- `docs/F6D_B.md`
- `docs/F6D_C.md`
- `docs/F6D_E.md`
- `docs/F6D_F.md`
- `docs/MIGRATION.md`
- `tests/test-results.md`

## Исторический реестр дефектов (снимок, не текущие статусы)

# Defect register — F3.7
D01–03 classifier confidence/context/intent: corrected in tested cases. D04–08 targeted retrieval, context, grounding, diagnostic state and escalation: managed workflow implemented; not general guarantees. D09 premature classification: bounded preflight fixes. D10–13 timeout coordination, startup indexing, external diagnostics and token optimization: F5. D14–17 count routing, context-free followups, inconsistent classification, unnecessary generation: corrected in tested cases. D18 information-collection step may be marked completed by generic failure; draft remains incomplete. D19–23 account/MFA/software/VPN/BIOS and KB reference issues: F37A passed original scenarios. D24 no authentication/ownership: blocker for public deployment, not local F4. D25 ambiguous paraphrases outside rules remain uncertain. Additional limitations: MFA yes/no phases are not separately modeled; generic failure after backup attempt may repeat question. Single-process locking, no retention/pagination, no draft supplementation, no external submission. Safety regex coverage is bounded, not universal secret detection. No claim of production readiness.

## F4 — дополнение

| ID | Статус |
|---|---|
| D26 | Исправлен в проверенной ветке VPN; контекстные правила ограничены |
| D27 | Исправлен в проверенных сценариях типизированных действий; пользователь подтвердил отсутствие цикла |
| D28 | Исправлен, пять автоматических сценариев MFA |
| D29 | Исправлен, два сценария исчерпания действий |
| D30 | Исправлен в проверенных цепочках; критерий TS-022 сохранён |
| D18 | Проверены три сценария сбора ресурсов; полнота произвольных сведений не гарантирована |

F4C-final: 198 тестов в среде Python 3.13.5; локальная регрессия 3.14.4 ожидается.

## F5C.1

- D24: authentication and ownership implemented; protected-mode integration passed for tested routes. Legacy mode remains local only. Existing owner audit and HTTPS remain deployment prerequisites.
- D38: early access-control responses lacked X-Request-ID. Middleware ordering corrected; automated regression passed, live retest pending.

## F5C.2 CLOSE — 29.11.2026

D38: live retest подтверждён пользователем. D10–13 и D31–37: улучшения реализованы, внешние задержки и полнота учёта ограничены.

| ID | Статус | Следующий шаг |
|---|---|---|
| D39 | Открыт: очередь записи SQLite | F6 A/B |
| D40 | Контролируемые проверки PASS | Реальный провайдер F6 |
| D41 | Контролируемые проверки PASS | Реальный провайдер F6 |
| D42 | Открыт: AI p95 | F6 |
| D43 | Неизвестный расход учитывается отдельно | F7, не полный биллинг |
| D44 | Инструмент расширен | Повтор F6 |
| D45 | Не воспроизведён в R4/R5 | Регрессия F6 |
| D46 | Не воспроизведён в R4/R5 | Регрессия F6 |
| D47 | Последние проверенные выборки в пределах 30 с | Реальный AI F6 |
| D48 | Проявление не воспроизведено fresh/reuse | Причина legacy не доказана |
| D49 | Открыт: p95 локальной диагностики | F6 A/B |

Условный GO диагностического этапа, не окончательная приёмка производительности.

## F5C.3 corrective candidate (pending live verification)
D50 Windows clarification: punctuation normalization and explicit rule. D51 positive remediation result: typed resolution and evidence. D52 neutral shared-resource title. D53 ambiguous phone: explicit clarification, MFA context required. D54–D56 profile prompt procedure completeness, no false promises, permission constraints; live semantic verification required. TS-004 and TS-014 strengthened. No defect is closed by this patch alone.

## F5C.3 CLOSE — 30.11.2026
D50–D53 закрыты в контрольных сценариях TS-010/030/015/033. D54–D56 закрыты только для локальных процедур (16 online + 16 offline); свободная генерация остаётся ограничением. D39/D42/D49 — F6; D43 — F7; D48 проявление устранено сменой транспорта, первопричина не доказана.

## F6A-P2.1 CLOSE — 02.12.2026
D57: closed locally — no mandatory consumer repository mounts; standalone and two-package Compose acceptance passed. D58: closed locally — installed package permissions corrected and verified in Windows/Docker. Linux VPS migration and permissions verification pending. E04 external connection failures retained as test incidents, not new application defects. D39/D42/D49 remain open.

## D59 — 02.12.2026 (corrective candidate)
Reproduced before and after GHCR update: explicit Outlook action + failure was not recognized; 818/819 generation tokens, action repeated. Shared pending-action parser extended with bounded explicit result patterns, action-bound reports, and noncompletion handling; preflight reuses it. Noncompletion does not mark evidence as completed; repeated noncompletion follows bounded escalation. Existing MFA special workflow unchanged. Automated regression: 255 passed on Python 3.13.5. Python 3.14.4, CI and live container acceptance pending. Not closed until verified. Arbitrary paraphrases remain unsupported; no unrestricted inference from LLM intent.

## D59 CLOSE — 03.12.2026
255/255 Python 3.14.4 local and CI PASS. GHCR c454217 HTTP acceptance PASS: original expanded Outlook failure recognized locally, KB-007:1 completed/not_resolved, KB-007:2 suggested, no unrecognized replies, no reported tokens. Closed for tested scope; arbitrary paraphrases remain limited. D39/D42/D49 open; D43 F7.
