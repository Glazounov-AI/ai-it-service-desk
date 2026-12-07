# API v1.1.0
JSON UTF-8. Внутренний адрес http://127.0.0.1:9992. Внешний HTTPS :8443 — ограниченный набор маршрутов; OpenAPI доступен только локально. Защищённый режим: Bearer для сервисных клиентов, cookie для публичного клиента (кроме /consult), отдельная cookie специалиста. Чужая сессия возвращает 404. POST с публичной cookie и POST оператора требуют точного Origin.

| Метод | Маршрут | Назначение |
|---|---|---|
| GET | /health | Liveness |
| GET | /identity | user_id, auth_required |
| POST | /public/bootstrap | Cookie и sessions |
| POST | /public/logout | Отзыв cookie |
| POST | /sessions | user_id; 201 SessionResponse, защищённая идентичность имеет приоритет |
| GET | /sessions/{id} | SessionResponse |
| GET/POST | /sessions/{id}/messages | История / query (1–2000), RagResponse |
| GET | /sessions/{id}/diagnostic-case | DiagnosticCase |
| GET/POST | /sessions/{id}/ticket-draft | TicketDraft |
| GET/POST | /sessions/{id}/ticket | Получение / регистрация |
| POST | /sessions/{id}/ticket/action | status, note, request_id |
| POST | /sessions/{id}/close | Закрытие диагностической сессии |
| GET | /procedures/{article_id} | RagResponse |
| POST | /consult | Stateless RagResponse; только сервисный доступ, не опубликован Nginx |
| POST | /operator/login | password |
| POST | /operator/logout | Отзыв cookie |
| GET | /operator/tickets | До 200 заявок |
| GET/POST | /operator/tickets/{sid} | Детали / status, note, request_id |

SessionResponse: id,user_id,status,created_at,updated_at,closed_at. RagResponse: query,answer,from_cache,model,retrieved_sources,usage,strategy,classification. MessageResponse: id,session_id,role,content,metadata,created_at. Полные схемы — локальный OpenAPI. X-Request-ID: 32 lowercase hex или генерируется сервером.

Статусы диагностики: new, clarifying, troubleshooting, awaiting_result, resolved, escalation_required, ticket_draft_ready, closed. Статусы заявки: registered → in_progress / resolved; in_progress → waiting_for_user / resolved; waiting_for_user → in_progress / resolved; resolved → in_progress. Закрытие допустимо из незакрытого состояния; closed неизменяем. Клиентские действия message, reject, closed; reject требует resolved и причину. note до 2000, request_id до 100 символов. Повтор одного ID в рамках заявки и actor не создаёт повторного события; возвращается текущее состояние, не сохранённый исходный HTTP-ответ.

401 — авторизация, 403 — запрет/Origin, 404 — отсутствующий ресурс или чужая сессия, 409 — конфликт, 422 — валидация, 429 — лимит, 502/503/504 — upstream. HTTP200 сам по себе не доказывает успешную диагностику. Не повторять автоматически диагностические запросы. DiagnosticAction содержит action_type, unrecognized_replies, evidence_message_id, result; troubleshooting_completed не означает устранение проблемы. Неполнота черновика отражается в missing_information и is_complete.
