# Развёртывание
Python 3.14.4, Linux amd64, UID/GID 10001. Production принят на Ubuntu, Docker Compose, Nginx. Service Desk 127.0.0.1:9992, RAG 127.0.0.1:9991; общая внешняя сеть glazounov-ai, независимые volumes ai-it-service-desk_app-data и rag-assistant_app-data. Не открывать backend наружу.

## Конфигурация
Создать сеть при её отсутствии (`docker network create glazounov-ai`). Подготовить приватный `.env.docker` по compose.yaml и .env.example; файл пользователей должен быть доступен UID 10001 и смонтирован read-only. SERVICE_DESK_USERS_HOST_FILE — абсолютный путь. SERVICE_DESK_PUBLIC_ACCESS=true, SERVICE_DESK_PUBLIC_ORIGIN и SERVICE_DESK_OPERATOR_ORIGIN = https://servicedesk.glazounov-ai.ru:8443. Сгенерировать SERVICE_DESK_OPERATOR_PASSWORD_HASH командой `python -m scripts.operator_password` в доверенной среде, пароль минимум 8 символов по умолчанию (SERVICE_DESK_OPERATOR_PASSWORD_MIN_LENGTH, диапазон 8–512); для production рекомендуется длинный уникальный пароль. Не использовать прежний операторский token hash. Сервисные credentials не менять. Не хранить секреты в Git.

Активный релиз на 07.12.2026: `/opt/ai-projects/releases/f6d-20261207T083930Z/ai-it-service-desk`, commit 541cef6, образ `ai-it-service-desk:f6d-541cef6`. RAG остаётся в отдельном релизе. `compose.delivery.yaml` на сервере задаёт принятый образ и команду Uvicorn с `--proxy-headers --forwarded-allow-ips 172.18.0.1`; адрес проверять по фактической сети Docker, не использовать wildcard. Один worker.

```sh
docker compose --env-file .env.docker -f compose.yaml -f compose.delivery.yaml config --quiet
docker compose --env-file .env.docker -f compose.yaml -f compose.delivery.yaml up -d --no-build --no-deps ai-it-service-desk
```
Перед запуском RAG должен отвечать /health/ready. Образ должен быть заранее собран или получен по проверенному digest. Не использовать down -v. Health SD — liveness, не качество RAG.

## Nginx
На 8443 разрешены /, /operator, /ui-assets/, /public/bootstrap, /public/logout, /sessions и /sessions/, /identity, /procedures/, /operator/login, /operator/logout, /operator/tickets и /operator/tickets/, /health. Остальное 404, включая /consult и OpenAPI. 443 не расширялся. Host/SNI проверяются. Для функциональных маршрутов X-Forwarded-For перезаписывается $remote_addr, Proto=https, Port=8443, Host=$http_host; body 64k, таймауты 5/120/120. Проверять nginx -t перед reload. Точный Origin включает порт. Ограничения внешней доступности зависят от сети клиента.

Проверить health обоих сервисов, публичный bootstrap, изоляцию сессий, вход/выход специалиста и регистрацию. См. [откат](IMAGE_UPDATE_ROLLBACK.md) и [резервирование](BACKUP_RESTORE.md).
