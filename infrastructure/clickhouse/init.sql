CREATE TABLE IF NOT EXISTS metrics.clicks
(
    event_id UUID,
    visitor_id UUID,
    session_id UUID,
    occurred_at DateTime64(3, 'UTC'),
    element_type LowCardinality(String),
    element_id String,
    page_path String,
    ingested_at DateTime64(3, 'UTC') DEFAULT now64(3)
)
ENGINE = ReplacingMergeTree
PARTITION BY toYYYYMM(occurred_at)
ORDER BY (toDate(occurred_at), event_id);

CREATE TABLE IF NOT EXISTS metrics.page_views
(
    event_id UUID,
    visitor_id UUID,
    session_id UUID,
    occurred_at DateTime64(3, 'UTC'),
    page_path String,
    duration_ms UInt64,
    ingested_at DateTime64(3, 'UTC') DEFAULT now64(3)
)
ENGINE = ReplacingMergeTree
PARTITION BY toYYYYMM(occurred_at)
ORDER BY (toDate(occurred_at), event_id);

CREATE TABLE IF NOT EXISTS metrics.quality_changes
(
    event_id UUID,
    visitor_id UUID,
    session_id UUID,
    occurred_at DateTime64(3, 'UTC'),
    film_id UUID,
    previous_quality LowCardinality(String),
    new_quality LowCardinality(String),
    position_ms UInt64,
    ingested_at DateTime64(3, 'UTC') DEFAULT now64(3)
)
ENGINE = ReplacingMergeTree
PARTITION BY toYYYYMM(occurred_at)
ORDER BY (toDate(occurred_at), event_id);

CREATE TABLE IF NOT EXISTS metrics.video_completions
(
    event_id UUID,
    visitor_id UUID,
    session_id UUID,
    occurred_at DateTime64(3, 'UTC'),
    film_id UUID,
    watch_duration_ms UInt64,
    ingested_at DateTime64(3, 'UTC') DEFAULT now64(3)
)
ENGINE = ReplacingMergeTree
PARTITION BY toYYYYMM(occurred_at)
ORDER BY (toDate(occurred_at), event_id);

CREATE TABLE IF NOT EXISTS metrics.search_filters
(
    event_id UUID,
    visitor_id UUID,
    session_id UUID,
    occurred_at DateTime64(3, 'UTC'),
    genre_ids Array(UUID),
    person_ids Array(UUID),
    rating_gte Nullable(Float32),
    rating_lte Nullable(Float32),
    ingested_at DateTime64(3, 'UTC') DEFAULT now64(3)
)
ENGINE = ReplacingMergeTree
PARTITION BY toYYYYMM(occurred_at)
ORDER BY (toDate(occurred_at), event_id);
