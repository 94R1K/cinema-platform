import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

DATA_DIR = ROOT / "data"
RESULTS_DIR = ROOT / "results"
RAW_RESULTS_DIR = RESULTS_DIR / "raw"

COLUMNS = (
    "event_id",
    "event_time",
    "event_date",
    "film_id",
    "user_id",
    "country",
    "device",
    "event_type",
    "watch_seconds",
    "progress_percent",
)


def env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    return int(value) if value not in (None, "") else default


def clickhouse_config() -> dict[str, object]:
    return {
        "host": os.getenv("CLICKHOUSE_HOST", "127.0.0.1"),
        "port": env_int("CLICKHOUSE_PORT", 9000),
        "user": os.getenv("CLICKHOUSE_USER", "default"),
        "password": os.getenv("CLICKHOUSE_PASSWORD", ""),
        "database": os.getenv("CLICKHOUSE_DATABASE", "benchmark"),
    }


def vertica_config() -> dict[str, object]:
    return {
        "host": os.getenv("VERTICA_HOST", "127.0.0.1"),
        "port": env_int("VERTICA_PORT", 5433),
        "user": os.getenv("VERTICA_USER", "benchmark"),
        "password": os.getenv("VERTICA_PASSWORD", ""),
        "database": os.getenv("VERTICA_DATABASE", "benchmark"),
        "autocommit": False,
        "tlsmode": "disable",
    }


def ensure_result_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    RAW_RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "charts").mkdir(parents=True, exist_ok=True)
