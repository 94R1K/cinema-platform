-- PostgreSQL bootstrap is intentionally limited to database-level
-- resources. Service-owned schemas and tables are created by each
-- service's migration system (Alembic or Django).

\getenv db_name DB_NAME
\getenv db_user DB_USER
\getenv db_password DB_PASSWORD

-- Create the service role if it does not exist.
SELECT format(
    'CREATE ROLE %I WITH LOGIN PASSWORD %L',
    :'db_user',
    :'db_password'
)
WHERE NOT EXISTS (
    SELECT 1
    FROM pg_roles
    WHERE rolname = :'db_user'
)
\gexec

-- Create the service database if it does not exist.
SELECT format(
    'CREATE DATABASE %I OWNER %I',
    :'db_name',
    :'db_user'
)
WHERE NOT EXISTS (
    SELECT 1
    FROM pg_database
    WHERE datname = :'db_name'
)
\gexec

-- Keep ownership and database-level access explicit.
SELECT format(
    'ALTER DATABASE %I OWNER TO %I',
    :'db_name',
    :'db_user'
)
\gexec

SELECT format(
    'REVOKE ALL ON DATABASE %I FROM PUBLIC',
    :'db_name'
)
\gexec
