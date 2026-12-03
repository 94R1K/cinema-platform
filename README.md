# cinema-platform

## Пароль ClickHouse при запуске

Перед запуском Compose задайте непустой `CLICKHOUSE_PASSWORD` в окружении
сервера или в корневом файле `.env` (он исключён из Git). Compose передаст
его сервисам `clickhouse` и `metrics-etl`.

Например, для запуска из терминала:

```bash
read -rsp 'ClickHouse password: ' CLICKHOUSE_PASSWORD
printf '\n'
export CLICKHOUSE_PASSWORD
docker compose up -d
```

При развёртывании через CI передайте `CLICKHOUSE_PASSWORD` из хранилища
секретов в окружение команды `docker compose`.
