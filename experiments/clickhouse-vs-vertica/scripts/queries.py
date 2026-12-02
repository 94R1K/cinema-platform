QUERIES = {
    "Q1_daily": """
        SELECT event_date,
               COUNT(*) AS events_count,
               SUM(watch_seconds) AS total_watch_seconds,
               AVG(progress_percent) AS avg_progress
        FROM benchmark.watch_events
        GROUP BY event_date
        ORDER BY event_date
    """,
    "Q2_top_films": """
        SELECT film_id,
               COUNT(*) AS events_count,
               SUM(watch_seconds) AS total_watch_seconds,
               AVG(progress_percent) AS avg_progress
        FROM benchmark.watch_events
        WHERE event_type = 'start'
        GROUP BY film_id
        ORDER BY events_count DESC
        LIMIT 20
    """,
    "Q3_country_device": """
        SELECT country,
               device,
               COUNT(*) AS events_count,
               SUM(watch_seconds) AS total_watch_seconds
        FROM benchmark.watch_events
        GROUP BY country, device
        ORDER BY total_watch_seconds DESC
    """,
    "Q4_daily_unique_users": """
        SELECT event_date,
               COUNT(DISTINCT user_id) AS unique_users
        FROM benchmark.watch_events
        GROUP BY event_date
        ORDER BY event_date
    """,
}
