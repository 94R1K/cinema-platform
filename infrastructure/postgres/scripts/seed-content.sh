#!/usr/bin/env bash

set -Eeuo pipefail

: "${DB_CONTENT_NAME:?Не задана переменная DB_CONTENT_NAME}"
: "${DB_CONTENT_USER:?Не задана переменная DB_CONTENT_USER}"
: "${DB_CONTENT_PASSWORD:?Не задана переменная DB_CONTENT_PASSWORD}"

export PGPASSWORD="$DB_CONTENT_PASSWORD"

psql_args=(
    --host=postgres
    --port="${PGPORT:-5432}"
    --username="$DB_CONTENT_USER"
    --dbname="$DB_CONTENT_NAME"
    --no-psqlrc
    --set=ON_ERROR_STOP=1
)

# Проверяем состояние всех таблиц перед загрузкой.
# Дамп загружается только в полностью пустые таблицы.
# Частично заполненную базу не изменяем, а считаем ошибочным состоянием.
table_state="$(psql "${psql_args[@]}" --tuples-only --no-align --command="
    SELECT CASE
        WHEN NOT EXISTS (SELECT 1 FROM content.film_work)
         AND NOT EXISTS (SELECT 1 FROM content.genre)
         AND NOT EXISTS (SELECT 1 FROM content.genre_film_work)
         AND NOT EXISTS (SELECT 1 FROM content.person)
         AND NOT EXISTS (SELECT 1 FROM content.person_film_work)
        THEN 'empty'

        WHEN EXISTS (SELECT 1 FROM content.film_work)
         AND EXISTS (SELECT 1 FROM content.genre)
         AND EXISTS (SELECT 1 FROM content.genre_film_work)
         AND EXISTS (SELECT 1 FROM content.person)
         AND EXISTS (SELECT 1 FROM content.person_film_work)
        THEN 'populated'

        ELSE 'partial'
    END;
")"

case "$table_state" in
    empty)
        echo "Таблицы схемы content пусты. Загружаем начальные данные..."
        psql "${psql_args[@]}" \
            --single-transaction \
            --file=/dumps/content-data.sql
        echo "Начальные данные схемы content успешно загружены."
        ;;
    populated)
        echo "В таблицах схемы content уже есть данные. Загрузка пропущена."
        ;;
    partial)
        echo "Ошибка: таблицы схемы content заполнены частично." >&2
        echo "Автоматическая загрузка остановлена, чтобы не смешивать данные." >&2
        exit 1
        ;;
    *)
        echo "Не удалось определить состояние таблиц схемы content." >&2
        exit 1
        ;;
esac
