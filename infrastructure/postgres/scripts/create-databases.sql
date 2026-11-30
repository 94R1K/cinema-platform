-- ============================================================
-- 1. Настройка переменных и создание роли/БД
-- ============================================================
\getenv db_name DB_NAME
\getenv db_user DB_USER
\getenv db_password DB_PASSWORD

-- Создаем роль, если она отсутствует
SELECT format('CREATE ROLE %I WITH LOGIN PASSWORD %L', :'db_user', :'db_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'db_user')
\gexec

-- Создаем базу данных, если она отсутствует
SELECT format('CREATE DATABASE %I OWNER %I', :'db_name', :'db_user')
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = :'db_name')
\gexec

-- Обеспечиваем правильного владельца и запрещаем публичный доступ
SELECT format('ALTER DATABASE %I OWNER TO %I', :'db_name', :'db_user')
\gexec

SELECT format('REVOKE ALL ON DATABASE %I FROM PUBLIC', :'db_name')
\gexec

-- Переключаемся в нужную базу
\connect :db_name

-- ============================================================
-- 2. Создание схемы и таблиц
-- ============================================================
SET ROLE :db_user;

CREATE SCHEMA IF NOT EXISTS content;
ALTER SCHEMA content OWNER TO :db_user;

SET default_tablespace = '';
SET default_table_access_method = heap;

CREATE TABLE IF NOT EXISTS content.film_work (
    id uuid NOT NULL PRIMARY KEY,
    title text NOT NULL,
    description text,
    creation_date date,
    rating double precision,
    certificate varchar(512),
    type text NOT NULL,
    file_path varchar(100),
    created timestamp without time zone,
    modified timestamp without time zone
);
ALTER TABLE content.film_work OWNER TO :db_user;

CREATE TABLE IF NOT EXISTS content.genre (
    id uuid NOT NULL PRIMARY KEY,
    name text NOT NULL,
    description text,
    created timestamp without time zone,
    modified timestamp without time zone
);
ALTER TABLE content.genre OWNER TO :db_user;

CREATE TABLE IF NOT EXISTS content.person (
    id uuid NOT NULL PRIMARY KEY,
    full_name text NOT NULL,
    created timestamp without time zone,
    modified timestamp without time zone
);
ALTER TABLE content.person OWNER TO :db_user;

CREATE TABLE IF NOT EXISTS content.genre_film_work (
    id uuid NOT NULL PRIMARY KEY,
    genre_id uuid NOT NULL REFERENCES content.genre(id) ON DELETE CASCADE,
    film_work_id uuid NOT NULL REFERENCES content.film_work(id) ON DELETE CASCADE,
    created timestamp without time zone
);
ALTER TABLE content.genre_film_work OWNER TO :db_user;

CREATE TABLE IF NOT EXISTS content.person_film_work (
    id uuid NOT NULL PRIMARY KEY,
    person_id uuid NOT NULL REFERENCES content.person(id) ON DELETE CASCADE,
    film_work_id uuid NOT NULL REFERENCES content.film_work(id) ON DELETE CASCADE,
    role text NOT NULL,
    created timestamp without time zone
);
ALTER TABLE content.person_film_work OWNER TO :db_user;


-- --
-- -- Name: film_work_creation_rating_idx; Type: INDEX; Schema: content; Owner: postgres
-- --

CREATE INDEX IF NOT EXISTS film_work_creation_rating_idx ON content.film_work USING btree (creation_date, rating);


-- --
-- -- Name: film_work_genre_idx; Type: INDEX; Schema: content; Owner: postgres
-- --

CREATE UNIQUE INDEX IF NOT EXISTS film_work_genre_idx ON content.genre_film_work USING btree (film_work_id, genre_id);


-- --
-- -- Name: film_work_person_role_idx; Type: INDEX; Schema: content; Owner: postgres
-- --

CREATE UNIQUE INDEX IF NOT EXISTS film_work_person_role_idx ON content.person_film_work USING btree (film_work_id, person_id, role);
