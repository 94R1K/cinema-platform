CREATE DATABASE IF NOT EXISTS benchmark;

CREATE TABLE IF NOT EXISTS benchmark.watch_events
(
    event_id UInt64,
    event_time DateTime64(3, 'UTC'),
    event_date Date,
    film_id UInt32,
    user_id UInt64,
    country LowCardinality(String),
    device LowCardinality(String),
    event_type LowCardinality(String),
    watch_seconds UInt32,
    progress_percent UInt8
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(event_date)
ORDER BY (event_date, film_id, country, device, user_id, event_id);
