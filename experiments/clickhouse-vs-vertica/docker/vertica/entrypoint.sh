#!/usr/bin/env bash
set -Eeuo pipefail

DB_NAME="${VERTICA_DB_NAME:-benchmark}"
DB_USER="${VERTICA_DB_USER:-dbadmin}"
DB_PASSWORD="${VERTICA_DB_PASSWORD:?VERTICA_DB_PASSWORD must be set}"
APP_USER="${VERTICA_APP_USER:-benchmark}"
APP_PASSWORD="${VERTICA_APP_PASSWORD:?VERTICA_APP_PASSWORD must be set}"
DATA_PATH="${VERTICA_DATA_PATH:-/data}"
CERT_DIR="/opt/vertica/config/https_certs"
NMA_LOG="/opt/vertica/log/nma.log"

log() {
    printf '[vertica-entrypoint] %s\n' "$*"
}

fail() {
    log "ОШИБКА: $*"
    exit 1
}

validate_identifier() {
    local name="$1"
    [[ "$name" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] \
        || fail "Недопустимый SQL-идентификатор: ${name}"
}

validate_identifier "$DB_NAME"
validate_identifier "$DB_USER"
validate_identifier "$APP_USER"

[[ "$APP_USER" != "$DB_USER" ]] \
    || fail "VERTICA_APP_USER должен отличаться от VERTICA_DB_USER"

# Файлы сервера в этом образе принадлежат UID 997 / GID 995.
# Образ не обязательно содержит соответствующие записи пользователей
# и групп, поскольку обычно Kubernetes-оператор добавляет их
# непосредственно при запуске контейнера.
if ! getent group 995 >/dev/null 2>&1; then
    groupadd --gid 995 verticadba
fi

if ! getent passwd "$DB_USER" >/dev/null 2>&1; then
    useradd \
        --uid 997 \
        --gid 995 \
        --create-home \
        --home-dir "/home/${DB_USER}" \
        --shell /bin/bash \
        "$DB_USER"
fi

DB_UID="$(id -u "$DB_USER")"
DB_GID="$(id -g "$DB_USER")"

mkdir -p "$DATA_PATH" /opt/vertica/log /vertica/tmp "$CERT_DIR"

# Не выполняем рекурсивную смену владельца каталога данных при каждом перезапуске.
# Файлы базы данных создаются от имени системного пользователя Vertica
# после предварительной настройки прав доступа к этому каталогу.
chown "$DB_UID:$DB_GID" "$DATA_PATH" /opt/vertica/log /vertica /vertica/tmp
chown -R "$DB_UID:$DB_GID" /opt/vertica/config "$CERT_DIR" "/home/${DB_USER}"

as_db_user() {
    local command
    printf -v command '%q ' "$@"
    su -s /bin/bash "$DB_USER" -c "$command"
}

run_admin_vsql() {
    as_db_user /opt/vertica/bin/vsql \
        -h 127.0.0.1 \
        -p 5433 \
        -U "$DB_USER" \
        -d "$DB_NAME" \
        -w "$DB_PASSWORD" \
        "$@"
}

escape_sql_literal() {
    printf '%s' "$1" | sed "s/'/''/g"
}

# Node Management Agent (NMA) требует наличия TLS-сертификатов
# даже для локальной конфигурации.
if [[ ! -s "${CERT_DIR}/rootca.pem" ]]; then
    log "Генерация TLS-сертификатов для Node Management Agent"

    as_db_user /bin/bash -c \
        "cd '${CERT_DIR}' && /opt/vertica/bin/gen_httpstls_json.sh" \
        > /tmp/vertica-generate-certs.log 2>&1 \
        || { cat /tmp/vertica-generate-certs.log; fail "Не удалось создать TLS-сертификаты"; }

    cp -f "${CERT_DIR}/rootca_cert.pem" "${CERT_DIR}/rootca.pem"
    cp -f "${CERT_DIR}/nma_cert.pem" "${CERT_DIR}/vertica_https.pem"
    cp -f "${CERT_DIR}/nma_key.pem" "${CERT_DIR}/vertica_https.key"
    cp -f "${CERT_DIR}/${DB_USER}_cert.pem" "${CERT_DIR}/${DB_USER}.pem"
    cp -f "${CERT_DIR}/${DB_USER}_key.pem" "${CERT_DIR}/${DB_USER}.key"

    chown "$DB_UID:$DB_GID" \
        "${CERT_DIR}/rootca.pem" \
        "${CERT_DIR}/vertica_https.pem" \
        "${CERT_DIR}/vertica_https.key" \
        "${CERT_DIR}/${DB_USER}.pem" \
        "${CERT_DIR}/${DB_USER}.key"
fi

log "Запуск Node Management Agent"

rm -f /opt/vertica/config/node_management_agent.pid

as_db_user /bin/bash -c \
    "nohup /opt/vertica/bin/node_management_agent > '${NMA_LOG}' 2>&1 & disown"

nma_ready=false

for _ in $(seq 1 60); do
    if (exec 3<>/dev/tcp/127.0.0.1/5554) 2>/dev/null; then
        nma_ready=true
        break
    fi
    sleep 1
done

if [[ "$nma_ready" != true ]]; then
    [[ -f "$NMA_LOG" ]] && cat "$NMA_LOG"
    fail "Node Management Agent не запустился на порту 5554"
fi

HOST_IP="$(grep -oE '^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' /etc/hosts | grep -v '^127\.' | head -n 1 || true)"

[[ -n "$HOST_IP" ]] || fail "Не удалось определить IPv4-адрес контейнера"

if [[ ! -d "${DATA_PATH}/${DB_NAME}" ]]; then
    log "Создание базы данных '${DB_NAME}' на узле ${HOST_IP}"

    as_db_user /opt/vertica/bin/vcluster create_db \
        --db-name "$DB_NAME" \
        --hosts "$HOST_IP" \
        --catalog-path "$DATA_PATH" \
        --data-path "$DATA_PATH" \
        --password "$DB_PASSWORD" \
        --skip-package-install \
        --force-cleanup-on-failure \
        --config-param "HttpServerConf=${CERT_DIR}/httpstls.json"
else
    log "Запуск существующей базы данных '${DB_NAME}' на узле ${HOST_IP}"

    as_db_user /opt/vertica/bin/vcluster start_db \
        --db-name "$DB_NAME" \
        --hosts "$HOST_IP" \
        --password "$DB_PASSWORD"
fi

log "Ожидание готовности SQL-подключений"

db_ready=false

for _ in $(seq 1 120); do
    if run_admin_vsql -c "SELECT 1" >/dev/null 2>&1; then
        db_ready=true
        break
    fi
    sleep 2
done

[[ "$db_ready" == true ]] || fail "База данных Vertica '${DB_NAME}' не перешла в состояние готовности"

APP_PASSWORD_SQL="$(escape_sql_literal "$APP_PASSWORD")"

APP_USER_EXISTS="$(run_admin_vsql -At -c \
    "SELECT COUNT(*) FROM v_catalog.users WHERE user_name = '${APP_USER}'" \
    | tr -d '[:space:]')"

if [[ "$APP_USER_EXISTS" == "0" ]]; then
    log "Создание пользователя приложения '${APP_USER}'"

    run_admin_vsql -c \
        "CREATE USER ${APP_USER} IDENTIFIED BY '${APP_PASSWORD_SQL}'"
else
    log "Обновление пароля пользователя приложения '${APP_USER}'"

    run_admin_vsql -c \
        "ALTER USER ${APP_USER} IDENTIFIED BY '${APP_PASSWORD_SQL}'"
fi

log "Выдача привилегий на уровне базы данных пользователю приложения '${APP_USER}'"

run_admin_vsql -c \
    "GRANT CREATE ON DATABASE ${DB_NAME} TO ${APP_USER}"

run_admin_vsql -c \
    "GRANT USAGE ON SCHEMA PUBLIC TO ${APP_USER}"

log "Проверка учетных данных пользователя приложения"

/opt/vertica/bin/vsql \
    -h 127.0.0.1 \
    -p 5433 \
    -U "$APP_USER" \
    -d "$DB_NAME" \
    -w "$APP_PASSWORD" \
    -c "SELECT CURRENT_USER, CURRENT_DATABASE();"

log "Vertica готова к работе: database=${DB_NAME}, application_user=${APP_USER}"

stop_database() {
    log "Остановка базы данных Vertica '${DB_NAME}'"

    as_db_user /opt/vertica/bin/vcluster stop_db \
        --db-name "$DB_NAME" \
        --password "$DB_PASSWORD" \
        || true
}

log_pid=""

shutdown() {
    stop_database

    if [[ -n "$log_pid" ]]; then
        kill "$log_pid" 2>/dev/null || true
        wait "$log_pid" 2>/dev/null || true
    fi

    exit 0
}

trap shutdown TERM INT

tail -F "$NMA_LOG" &
log_pid="$!"

wait "$log_pid"
