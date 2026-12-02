CREATE SCHEMA IF NOT EXISTS benchmark;

CREATE TABLE IF NOT EXISTS benchmark.watch_events
(
    event_id BIGINT NOT NULL,
    event_time TIMESTAMP NOT NULL,
    event_date DATE NOT NULL,
    film_id INT NOT NULL,
    user_id BIGINT NOT NULL,
    country VARCHAR(2) NOT NULL,
    device VARCHAR(16) NOT NULL,
    event_type VARCHAR(16) NOT NULL,
    watch_seconds INT NOT NULL,
    progress_percent INT NOT NULL
)
ORDER BY event_date, film_id, country, device, user_id, event_id
UNSEGMENTED ALL NODES;
