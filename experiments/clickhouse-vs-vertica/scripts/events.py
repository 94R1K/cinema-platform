import random
from datetime import date, datetime, time, timedelta, timezone

COUNTRIES = ("RU", "US", "DE", "FR", "GB", "BR", "IN", "JP", "CA", "NL")
DEVICES = ("web", "mobile", "tv", "tablet")
EVENT_TYPES = ("start", "progress", "complete", "stop")
EVENT_WEIGHTS = (20, 55, 15, 10)


def make_event(
    event_id: int,
    rng: random.Random,
    start_date: date,
    days: int,
) -> tuple[object, ...]:
    seconds_from_start = rng.randrange(days * 24 * 60 * 60)
    event_dt = datetime.combine(start_date, time.min, tzinfo=timezone.utc)
    event_dt += timedelta(
        seconds=seconds_from_start, milliseconds=rng.randrange(1000)
    )
    event_type = rng.choices(EVENT_TYPES, weights=EVENT_WEIGHTS, k=1)[0]
    
    if event_type == "complete":
        progress = 100
    elif event_type == "start":
        progress = rng.randint(0, 15)
    else:
        progress = rng.randint(1, 99)
    
    watch_seconds = rng.randint(5, 7200)
    if event_type == "complete":
        watch_seconds = rng.randint(1200, 7200)
    
    return (
        event_id,
        event_dt.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
        event_dt.date().isoformat(),
        rng.randint(1, 1000),
        rng.randint(1, 100_000),
        rng.choice(COUNTRIES),
        rng.choice(DEVICES),
        event_type,
        watch_seconds,
        progress,
    )
