# cinema-platform

## Sentry для учебного окружения

В `compose.yaml` добавлен Sentry 9.1.2 с отдельными PostgreSQL 11 и Redis 5.
Образ [`sentry:latest` устарел](https://hub.docker.com/_/sentry/), поэтому
версия закреплена явно. При запуске с `compose.local.yaml` интерфейс доступен
на Docker-хосте по адресу <http://127.0.0.1:9000>.

Скопируйте `infrastructure/sentry/.env.example` в
`infrastructure/sentry/.env`, задайте одинаковый случайный пароль в
`SENTRY_DB_PASSWORD` и `POSTGRES_PASSWORD`, а также секретный ключ
`SENTRY_SECRET_KEY`. Ключ можно получить командой:

```bash
docker run --rm sentry:9.1.2 config generate-secret-key
```

После запуска Compose выполните миграции и создайте администратора:

```bash
docker compose -f compose.yaml -f compose.local.yaml up -d --build
docker compose -f compose.yaml -f compose.local.yaml exec sentry-api sentry upgrade
```

Файл `infrastructure/sentry/.env` исключён из Git. Данные Sentry хранятся в
отдельных томах. Этот стек повторяет учебный пример и не обновляется как
современный self-hosted Sentry; использовать его следует только локально.

### Подключение сервисов

Создайте в Sentry проекты для `admin-panel`, `auth`, `content`, `metricks-api`,
`etl` и `metrics-etl`.
В настройках каждого проекта скопируйте DSN в соответствующий файл
`services/<имя>/.env` как `SENTRY_DSN`. В адресе DSN замените
`127.0.0.1:9000` (или `localhost:9000`) на `sentry-api:9000`: контейнеры
обращаются друг к другу по имени сервиса внутри сети Compose. Ключи и ID
проекта в DSN оставьте без изменений. Если `SENTRY_DSN` пуст, отправка ошибок
отключена.

После заполнения DSN пересоберите сервисы:

```bash
docker compose -f compose.yaml -f compose.local.yaml up -d --build \
  admin-panel auth content metricks-api etl metrics-etl
```

Для совместимости с учебным Sentry 9.1.2 используется `sentry-sdk==1.45.0`:
ошибки отправляются через поддерживаемый сервером `/store` endpoint.
Трассировки и мониторинг сессий SDK не включены. Сбор локальных переменных
кадра отключён из-за несовместимости этого SDK с Python 3.14; traceback
исключения сохраняется. ETL-процессы отправляют в Sentry только фатальные
исключения перед завершением. Ошибки событий, уже обработанные через повторные
попытки или dead-letter topic, не отправляются отдельно.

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

## Контейнеры ELK

Для логов используется отдельный `elasticsearch-logs`: поисковый
`elasticsearch` продолжает хранить индексы фильмов. Filebeat читает логи
контейнеров приложения из Docker, отправляет их в Logstash на порт `5044`,
а Logstash записывает события в индексы `cinema-logs-*`. Собираются логи
`content`, `content-seed`, `admin-panel`, `etl`, `auth`, `metricks-api`,
`metrics-etl` и `nginx`; контейнеры без метки `cinema_logs` Filebeat пропускает.

После запуска ELK перечитайте pipeline Logstash и запустите Filebeat:

```bash
sudo docker compose -f compose.yaml restart logstash
sudo docker compose -f compose.yaml up -d filebeat
```

Чтобы проверить всю цепочку до запуска приложений, отправьте пробную строку
из контейнера с меткой `cinema_logs`:

```bash
sudo docker run --rm --name cinema-log-probe --label cinema_logs=true \
  --log-driver json-file --entrypoint /bin/sh \
  docker.elastic.co/beats/filebeat:9.5.1 \
  -c 'echo cinema-log-probe; sleep 30'
```

Уже работающие контейнеры приложений нужно пересоздать, чтобы Docker применил
метку `cinema_logs` и формат `json-file`. При обычном `docker compose up -d`
Compose пересоздаст изменённые сервисы. После появления новых логов проверьте
число документов:

```bash
sudo docker compose -f compose.yaml exec elasticsearch-logs \
  curl -fsS 'http://localhost:9200/cinema-logs-*/_count'
```

В Kibana создайте представление данных `cinema-logs-*` с полем времени
`@timestamp`, затем откройте Discover. Поиск по имени сервиса выполняется,
например, запросом `service.name: "content"`, по тексту — запросом в поле
`message`. При локальном запуске с `compose.local.yaml` Kibana доступна на
<http://127.0.0.1:5601>, API Elasticsearch для логов — на
<http://127.0.0.1:9201>.

## Повторная отправка метрик

Чтобы повторить запрос после потери HTTP-ответа, клиент должен создать
`event_id` заранее и передавать тот же UUID при каждом повторе. API хранит
подтверждение Kafka в Redis 24 часа и возвращает прежний ответ `202` без
повторной публикации. Если тот же ID использован для другого события, API
возвращает `409`.

При неопределённом результате отправки API возвращает `503` и не отправляет
событие повторно в течение срока хранения ключа: Kafka могла его принять.
После истечения 24 часов повторная публикация возможна. Без переданного
клиентом `event_id` API по-прежнему генерирует новый UUID для каждого запроса.
Сохранность ключей при аварийном перезапуске зависит от настроек Redis.

## Ошибочные события при загрузке метрик

ETL повторяет временные сбои ClickHouse с паузой. Если ClickHouse отвергает
содержимое строки, ETL выделяет её из пачки и отправляет в топик
`metrics.dead_letter`. Туда же отправляются события, не прошедшие проверку
схемы. Сообщение содержит исходный топик, партицию и смещение, исходный
payload в Base64 и причину отказа. Для ошибок ClickHouse оно также содержит
подготовленную строку; при ошибке схемы поле `row` равно `null`. Смещения
исходных топиков подтверждаются только после подтверждения записи в этот
топик и загрузки остальных строк.
