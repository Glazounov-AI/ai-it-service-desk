# AI IT Service Desk
AI-ассистент первой линии IT-поддержки с собственной регистрацией обращений и рабочим местом специалиста. Функциональный MVP развёрнут на VPS и принят в проверенном объёме. Целевой релиз v1.1.0; принятый production-коммит `541cef6`.

- [Интерфейс клиента](https://servicedesk.glazounov-ai.ru:8443/)
- [Интерфейс специалиста](https://servicedesk.glazounov-ai.ru:8443/operator) (пароль)

## Возможности
Классификация, уточнение, диагностика по 16 статьям KB, локальные утверждённые процедуры, обращение к отдельному RAG Assistant, безопасная эскалация, черновик и регистрация заявки, переписка и закрытие. Категории: ACCESS, MFA, EMAIL, VPN, SOFTWARE, HARDWARE, NETWORK, OTHER. Административные действия не выполняются; внешняя ITSM не подключена.

```text
Клиент → FastAPI / управляемая диагностика → локальная KB / RAG Assistant
       → SQLite: сессии, сообщения, случаи, заявки, события
Специалист → защищённый интерфейс → решение / комментарий → клиент
```
Python 3.14.4, FastAPI, Pydantic, HTTPX, SQLite WAL, Docker Compose, Nginx HTTPS. Клиентская cookie-сессия без ручного токена, отдельная парольная авторизация специалиста. Обновление заявки каждые 5 секунд. Один процесс приложения.

## Документация
- [Описание и архитектура](docs/project-description.md)
- [Руководство пользователя](docs/user-guide.md)
- [API](docs/API_CONTRACT.md)
- [База знаний](docs/knowledge-base-guide.md) и [интеграционный пакет](docs/RAG_INTEGRATION_PACKAGE.md)
- [Развёртывание](docs/DEPLOYMENT.md), [обновление и откат](docs/IMAGE_UPDATE_ROLLBACK.md), [резервирование](docs/BACKUP_RESTORE.md)
- [CI](docs/CI.md), [GHCR](docs/GHCR.md)
- [Приёмка](docs/F6D_ACCEPTANCE.md), [итоговый отчёт](docs/F6D_FINAL_REPORT.md), [ограничения](docs/DEFECT_REGISTER.md)
- [Ресурсы](docs/RESOURCE_PASSPORT.md), [качество](docs/QUALITY_EVALUATION.md), [экономические измерения](docs/ECONOMIC_BASELINE.md)

## Проверки
261 автоматический тест, 18 браузерных проверок, 13 проверок маршрутов Nginx, 5 проверок дедупликации, восстановление 6 SQLite-баз. Это отдельные проверки, не единый суммарный показатель качества. Нагрузочный SLA и коммерческая готовность не заявляются.

## Разработка
Установить Python 3.14.4, создать виртуальное окружение, установить `requirements.txt` и `requirements-dev.txt`, выполнить `python -m pytest`. Для Docker и защищённой конфигурации использовать руководство развёртывания. Не публиковать секреты и локальные БД.

## English summary
First-line IT support assistant with KB-grounded diagnostics, internal ticket registration, browser sessions and a password-protected operator workspace. Separate RAG service, SQLite persistence, Docker and HTTPS. Functional MVP accepted in the tested scope; no external ITSM integration or administrative execution. See the documentation above for deployment, API, acceptance and limitations.

<!-- F8-ACCEPTANCE -->
## F8 — локальная приёмка
Ветка feature/f8-semantic-core: 419/419 суммарных тестов двух проектов; 4/4 ручных сценария. Production не обновлялся. [Протокол](docs/F8_FINAL_REPORT.md), [миграции](docs/F8_MIGRATIONS.md), [резервирование](docs/F8_BACKUP_RESTORE.md), [технический долг](docs/F8_TECHNICAL_DEBT.md), [план VPS](docs/F8_UPGRADE_VPS.md).
