# Резервирование и восстановление
Production: `/usr/local/sbin/ai-vps-backup`, systemd `ai-vps-backup.service` и `ai-vps-backup.timer`, ежедневно 03:00 UTC. Активные каталоги определяются по Compose working_dir контейнеров. Холодный backup останавливает оба приложения, архивирует конфигурацию и оба тома, запускает сервисы, проверяет HTTP health и SHA256. Не совмещать с развёртыванием. Хранение: `/opt/backups/automatic/daily` (7) и weekly (4); первый успешный архив недели. Ручные архивы не удаляются. Архив содержит секреты: root-only, переносить off-host в защищённом виде. SHA256 проверяет целостность, не подлинность. Шифрование автоматического архива не подтверждено.

```sh
sudo systemctl start ai-vps-backup.service
sudo systemctl show ai-vps-backup.service -p Result -p ExecMainStatus
sudo journalctl -u ai-vps-backup.service -n 35 --no-pager
sudo systemctl list-timers ai-vps-backup.timer --all
```
Проверенный архив: `ai-vps-20261207T094604Z.tar.gz`, около 7 секунд полный цикл, не измеренный downtime. Внутри config.tar.gz, rag-assistant-volume.tar.gz, ai-it-service-desk-volume.tar.gz, SHA256SUMS. Проверять внешний .sha256 и внутренний SHA256SUMS.

Восстановление: распаковать доверенный архив в отдельный root-only каталог; проверить суммы; извлечь каждый volume отдельно. SQLite WAL проверять на writable изолированной копии (`PRAGMA integrity_check`, для SD также `foreign_key_check`). Не перезаписывать production. Проверить наличие обоих compose.delivery.yaml в config.tar.gz. Для полноценного запуска использовать отдельный проект/сеть/порт, согласованные credentials и образы. Полное восстановление VPS с нуля не испытано; RPO/RTO не измерены. После проверки удалить временные копии.

Для отдельного SD доступны `bash scripts/backup.sh /secure/backups/ai-it-service-desk`, `bash scripts/healthcheck.sh`, `bash scripts/restore.sh /secure/backups/ai-it-service-desk/ARCHIVE.tar.gz ai-it-service-desk_restore_test01`. Эти скрипты не заменяют полный VPS backup; restore создаёт новый volume, не перезаписывает существующий.
