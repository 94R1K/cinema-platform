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

# Сверяем количество записей с исходным дампом.
# Загружаем данные только в пустые таблицы, повторную загрузку пропускаем.
# Если данные отличаются от дампа, останавливаем запуск, не изменяя базу.
table_state="$(psql "${psql_args[@]}" --tuples-only --no-align --command="
    SELECT CASE
        WHEN (SELECT count(*) FROM content.film_work) = 0
         AND (SELECT count(*) FROM content.genre) = 0
         AND (SELECT count(*) FROM content.genre_film_work) = 0
         AND (SELECT count(*) FROM content.person) = 0
         AND (SELECT count(*) FROM content.person_film_work) = 0
        THEN 'empty'

        WHEN (SELECT count(*) FROM content.film_work) = 999
         AND (SELECT count(*) FROM content.genre) = 26
         AND (SELECT count(*) FROM content.genre_film_work) = 2231
         AND (SELECT count(*) FROM content.person) = 4166
         AND (SELECT count(*) FROM content.person_film_work) = 5783
        THEN 'seeded'

        ELSE 'unexpected'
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
    seeded)
        echo "В базе уже есть полный набор начальных данных. Загрузка пропущена."
        ;;
    unexpected)
        echo "Ошибка: содержимое таблиц схемы content не соответствует ожидаемому состоянию." >&2
        echo "Проверьте данные вручную. Автоматическая загрузка остановлена." >&2
        exit 1
        ;;
    *)
        echo "Не удалось определить состояние таблиц схемы content." >&2
        exit 1
        ;;
esac
