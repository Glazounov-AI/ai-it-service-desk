# Resource passport — ai-it-service-desk

Measured 2026-12-01–02, Windows Docker Desktop, Linux containers, Docker Engine 29.4.1, Python 3.14.4, image tag `ai-it-service-desk:f6a-p1`, UID/GID 10001, port 9992. Docker memory limit displayed: 7.675 GiB (shared engine capacity, not a per-service allocation).

| Metric | Measurement |
|---|---|
| Image size (inspect .Size) | 49800927 bytes |
| Working / restored volume (du -sk) | 44 / 44 KiB |
| Backup archive | 2095 bytes |
| Idle RAM / CPU (single restored-container snapshot) | 44.02 MiB / 0.21% |
| Backup operation duration | 5.0288817 s |
| Stop command duration | 0.6635368 s |
| Restore duration | Not recorded |
| Full cold start to readiness | Not measured |
| Peak RAM / CPU | Pending F6B |

Backup duration includes script overhead and restart, not measured downtime. Host CPU/RAM and exact image ID not recorded in this run. Linux VPS measurements pending F6B.

## P3.3 — опубликованные образы
SD до D59 inspect .Size 50801016 bytes (48.45 MiB); размер D59 не измерен. Это отдельное измерение, не размер docker image ls. Пиковые ресурсы, полный cold start, Linux latency и restore duration остаются неизмеренными. Не переносить idle-метрики старых образов на новые без измерений.
