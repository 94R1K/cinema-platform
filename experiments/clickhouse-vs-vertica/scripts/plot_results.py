import csv
import math
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt

from config import RAW_RESULTS_DIR, ROOT

ENGINE_NAMES = {
    "clickhouse": "ClickHouse",
    "vertica": "Vertica",
}

QUERY_NAMES = {
    "Q1_daily": "Агрегация по дням",
    "Q2_top_films": "Топ-20 фильмов",
    "Q3_country_device": "Страны и устройства",
    "Q4_daily_unique_users": "Уникальные пользователи по дням",
}

QUERY_ORDER = tuple(QUERY_NAMES)
CLIENT_ORDER = (1, 4, 8, 16)


def read_csv(name: str) -> list[dict[str, str]]:
    path = RAW_RESULTS_DIR / name
    if not path.exists():
        print(f"Файл {path} не найден; соответствующий график пропущен.")
        return []
    
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def read_many(pattern: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for path in sorted(RAW_RESULTS_DIR.glob(pattern)):
        with path.open(encoding="utf-8", newline="") as file:
            rows.extend(csv.DictReader(file))
    if not rows:
        print(f"По шаблону {pattern!r} в {RAW_RESULTS_DIR} файлы не найдены.")
    return rows


def number(row: dict[str, str], field: str) -> float | None:
    value = row.get(field, "")
    if value in (None, ""):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def engine_name(engine: str) -> str:
    return ENGINE_NAMES.get(engine, engine)


def query_name(query: str) -> str:
    return QUERY_NAMES.get(query, query)


def percentile(values: list[float], percent: float) -> float:
    """Использует тот же индексный способ расчёта, что и benchmark-скрипты."""
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(round((len(ordered) - 1) * percent), len(ordered) - 1)
    return ordered[index]


def save_chart(output: Path, filename: str) -> None:
    plt.tight_layout()
    plt.savefig(output / filename, dpi=160, bbox_inches="tight")
    plt.close()
    print(f"Создан график: {filename}")


def plot_query_latency(
    rows: list[dict[str, str]],
    metric: str,
    title: str,
    filename: str,
    output: Path,
) -> None:
    valid = [
        row for row in rows
        if row.get("query") in QUERY_NAMES and number(row, metric) is not None
    ]
    if not valid:
        print(f"Нет данных для графика {filename}.")
        return
    
    queries = [
        query for query in QUERY_ORDER
        if any(row["query"] == query for row in valid)
    ]
    engines = [
        engine for engine in ENGINE_NAMES
        if any(row["engine"] == engine for row in valid)
    ]
    width = 0.36
    positions = list(range(len(queries)))
    
    for index, engine in enumerate(engines):
        values: list[float] = []
        for query in queries:
            matching = [
                number(row, metric)
                for row in valid
                if row["engine"] == engine and row["query"] == query
            ]
            present = [value for value in matching if value is not None]
            values.append(present[-1] if present else math.nan)
        
        offsets = [
            position + (index - (len(engines) - 1) / 2) * width
            for position in positions
        ]
        plt.bar(offsets, values, width, label=engine_name(engine))
    
    plt.xticks(
        positions,
        [query_name(query) for query in queries],
        rotation=12,
        ha="right",
    )
    plt.ylabel("Время выполнения, мс")
    plt.xlabel("Аналитический запрос")
    plt.title(title)
    plt.legend(title="СУБД")
    plt.grid(axis="y", alpha=0.25)
    save_chart(output, filename)


def plot_concurrency_metric(
    rows: list[dict[str, str]],
    metric: str,
    title: str,
    ylabel: str,
    filename: str,
    output: Path,
) -> None:
    valid = [row for row in rows if number(row, metric) is not None]
    if not valid:
        print(f"Нет данных для графика {filename}.")
        return
    
    for engine in ENGINE_NAMES:
        subset = sorted(
            (row for row in valid if row.get("engine") == engine),
            key=lambda row: int(row["clients"]),
        )
        if not subset:
            continue
        plt.plot(
            [int(row["clients"]) for row in subset],
            [number(row, metric) for row in subset],
            marker="o",
            linewidth=2,
            label=engine_name(engine),
        )
    
    plt.xlabel("Количество одновременных клиентов")
    plt.ylabel(ylabel)
    plt.title(title)
    plt.xticks(CLIENT_ORDER)
    plt.legend(title="СУБД")
    plt.grid(alpha=0.25)
    save_chart(output, filename)


def plot_concurrency_query_p95(
    rows: list[dict[str, str]],
    output: Path,
) -> None:
    grouped: dict[tuple[str, int, str], list[float]] = defaultdict(list)
    for row in rows:
        if row.get("error"):
            continue
        if (
            row.get("engine") not in ENGINE_NAMES
            or row.get("query") not in QUERY_NAMES
        ):
            continue
        elapsed = number(row, "elapsed_ms")
        if elapsed is None:
            continue
        try:
            clients = int(row["clients"])
        except (KeyError, ValueError):
            continue
        grouped[(row["engine"], clients, row["query"])].append(elapsed)
    
    for query in QUERY_ORDER:
        has_data = any(key[2] == query for key in grouped)
        if not has_data:
            continue
        
        for engine in ENGINE_NAMES:
            points = sorted(
                (
                    (clients, percentile(values, 0.95))
                    for (current_engine, clients, current_query), values
                    in grouped.items()
                    if current_engine == engine and current_query == query
                ),
                key=lambda item: item[0],
            )
            if not points:
                continue
            plt.plot(
                [point[0] for point in points],
                [point[1] for point in points],
                marker="o",
                linewidth=2,
                label=engine_name(engine),
            )
        
        plt.xlabel("Количество одновременных клиентов")
        plt.ylabel("P95 времени выполнения, мс")
        plt.title(
            f"P95 при параллельной нагрузке: {query_name(query)}"
        )
        plt.xticks(CLIENT_ORDER)
        plt.legend(title="СУБД")
        plt.grid(alpha=0.25)
        save_chart(
            output, f"concurrency_p95_{query.split('_')[0].lower()}.png"
        )


def plot_concurrency_scaling(
    rows: list[dict[str, str]],
    output: Path,
) -> None:
    valid = [row for row in rows if number(row, "qps") is not None]
    if not valid:
        print("Нет данных для графика concurrency_scaling.png.")
        return
    
    plotted = False
    for engine in ENGINE_NAMES:
        subset = sorted(
            (row for row in valid if row.get("engine") == engine),
            key=lambda row: int(row["clients"]),
        )
        baseline_rows = [row for row in subset if int(row["clients"]) == 1]
        if not subset or not baseline_rows:
            continue
        baseline = number(baseline_rows[0], "qps")
        if baseline is None or baseline <= 0:
            continue
        
        plt.plot(
            [int(row["clients"]) for row in subset],
            [float(number(row, "qps")) / baseline for row in subset],
            marker="o",
            linewidth=2,
            label=engine_name(engine),
        )
        plotted = True
    
    if not plotted:
        print(
            "Для графика масштабирования необходимы результаты с 1 клиентом."
        )
        plt.close()
        return
    
    clients = sorted({int(row["clients"]) for row in valid})
    if clients:
        plt.plot(
            clients,
            clients,
            linestyle="--",
            color="gray",
            label="Идеальное линейное масштабирование",
        )
    
    plt.xlabel("Количество одновременных клиентов")
    plt.ylabel("Ускорение QPS относительно 1 клиента, раз")
    plt.title("Масштабирование пропускной способности")
    plt.xticks(CLIENT_ORDER)
    plt.legend()
    plt.grid(alpha=0.25)
    save_chart(output, "concurrency_scaling.png")


def plot_realtime_insert_throughput(
    rows: list[dict[str, str]],
    output: Path,
) -> None:
    valid = [row for row in rows if
             number(row, "insert_rows_per_second") is not None]
    if not valid:
        print(
            "Нет данных для графика realtime_insert_throughput.png."
        )
        return
    
    # Если в summary несколько запусков, отображаем каждый отдельно.
    labels = [engine_name(row.get("engine", "")) for row in valid]
    values = [number(row, "insert_rows_per_second") or 0.0 for row in valid]
    plt.bar(labels, values)
    plt.xlabel("СУБД")
    plt.ylabel("Записанных строк в секунду")
    plt.title(
        "Пропускная способность записи при одновременном чтении"
    )
    plt.grid(axis="y", alpha=0.25)
    save_chart(output, "realtime_insert_throughput.png")


def plot_realtime_read_p95(
    rows: list[dict[str, str]],
    output: Path,
) -> None:
    grouped: dict[tuple[str, str], list[float]] = defaultdict(list)
    for row in rows:
        if row.get("operation") != "read" or row.get("error"):
            continue
        if (
            row.get("engine") not in ENGINE_NAMES
            or row.get("query") not in QUERY_NAMES
        ):
            continue
        elapsed = number(row, "elapsed_ms")
        if elapsed is not None:
            grouped[(row["engine"], row["query"])].append(elapsed)
    
    if not grouped:
        print("Нет данных для графика realtime_read_p95.png.")
        return
    
    queries = [
        query for query in QUERY_ORDER
        if any(key[1] == query for key in grouped)
    ]
    engines = [
        engine for engine in ENGINE_NAMES
        if any(key[0] == engine for key in grouped)
    ]
    width = 0.36
    positions = list(range(len(queries)))
    
    for index, engine in enumerate(engines):
        values = [
            percentile(grouped[(engine, query)], 0.95)
            if (engine, query) in grouped
            else math.nan
            for query in queries
        ]
        offsets = [
            position + (index - (len(engines) - 1) / 2) * width
            for position in positions
        ]
        plt.bar(offsets, values, width, label=engine_name(engine))
    
    plt.xticks(
        positions,
        [query_name(query) for query in queries],
        rotation=12,
        ha="right",
    )
    plt.xlabel("Аналитический запрос")
    plt.ylabel("P95 времени чтения, мс")
    plt.title(
        "Задержка аналитических запросов при одновременной записи"
    )
    plt.legend(title="СУБД")
    plt.grid(axis="y", alpha=0.25)
    save_chart(output, "realtime_read_p95.png")


def plot_realtime_write_latency(
    rows: list[dict[str, str]],
    output: Path,
) -> None:
    grouped: dict[str, list[float]] = defaultdict(list)
    for row in rows:
        if row.get("operation") != "write" or row.get("error"):
            continue
        engine = row.get("engine", "")
        if engine not in ENGINE_NAMES:
            continue
        elapsed = number(row, "elapsed_ms")
        if elapsed is not None:
            grouped[engine].append(elapsed)
    
    engines = [engine for engine in ENGINE_NAMES if grouped.get(engine)]
    if not engines:
        print("Нет данных для графика realtime_write_latency.png.")
        return
    
    width = 0.36
    positions = list(range(len(engines)))
    medians = [statistics.median(grouped[engine]) for engine in engines]
    p95_values = [percentile(grouped[engine], 0.95) for engine in engines]
    
    plt.bar(
        [position - width / 2 for position in positions],
        medians,
        width,
        label="Медиана",
    )
    plt.bar(
        [position + width / 2 for position in positions],
        p95_values,
        width,
        label="P95",
    )
    plt.xticks(positions, [engine_name(engine) for engine in engines])
    plt.xlabel("СУБД")
    plt.ylabel("Время одной пакетной записи, мс")
    plt.title("Задержка пакетной записи при одновременном чтении")
    plt.legend()
    plt.grid(axis="y", alpha=0.25)
    save_chart(output, "realtime_write_latency.png")


def plot_storage_size(rows: list[dict[str, str]], output: Path) -> None:
    valid = [
        row for row in rows
        if (
            row.get("engine") in ENGINE_NAMES
            and number(row, "disk_size_mib") is not None
        )
    ]
    if not valid:
        print(
            "Нет данных для графика storage_size.png. "
            "Сначала запусти storage_stats.py."
        )
        return
    
    engines = [
        engine for engine in ENGINE_NAMES
        if any(row["engine"] == engine for row in valid)
    ]
    values = []
    for engine in engines:
        engine_rows = [row for row in valid if row["engine"] == engine]
        values.append(
            sum(number(row, "disk_size_mib") or 0.0 for row in engine_rows)
        )
    
    plt.bar([engine_name(engine) for engine in engines], values)
    plt.xlabel("СУБД")
    plt.ylabel("Размер на диске, МБ")
    plt.title("Размер хранения таблицы watch_events")
    plt.grid(axis="y", alpha=0.25)
    save_chart(output, "storage_size.png")


def main() -> None:
    output = ROOT / "results" / "charts"
    output.mkdir(parents=True, exist_ok=True)
    
    # Шрифт DejaVu Sans входит в Matplotlib и поддерживает кириллицу.
    plt.rcParams["font.family"] = "DejaVu Sans"
    plt.rcParams["axes.unicode_minus"] = False
    
    query_rows = (
        read_csv("summary_queries_clickhouse.csv")
        + read_csv("summary_queries_vertica.csv")
    )
    plot_query_latency(
        query_rows,
        "median_ms",
        "Медианное время выполнения аналитических запросов",
        "query_latency.png",
        output,
    )
    plot_query_latency(
        query_rows,
        "p95_ms",
        "P95 времени выполнения аналитических запросов",
        "query_latency_p95.png",
        output,
    )
    
    concurrency_rows = (
        read_csv("summary_concurrency_clickhouse.csv")
        + read_csv("summary_concurrency_vertica.csv")
    )
    plot_concurrency_metric(
        concurrency_rows,
        "qps",
        "Пропускная способность при параллельной нагрузке",
        "Запросов в секунду (QPS)",
        "concurrency_qps.png",
        output,
    )
    plot_concurrency_metric(
        concurrency_rows,
        "p95_ms",
        "P95 задержки при параллельной нагрузке",
        "P95 времени выполнения, мс",
        "concurrency_p95.png",
        output,
    )
    plot_concurrency_query_p95(read_many("raw_concurrency_*.csv"), output)
    plot_concurrency_scaling(concurrency_rows, output)
    
    realtime_summary_rows = (
        read_csv("summary_realtime_clickhouse.csv")
        + read_csv("summary_realtime_vertica.csv")
    )
    realtime_raw_rows = read_many("raw_realtime_*.csv")
    plot_realtime_insert_throughput(realtime_summary_rows, output)
    plot_realtime_read_p95(realtime_raw_rows, output)
    plot_realtime_write_latency(realtime_raw_rows, output)
    
    plot_storage_size(read_csv("storage_stats.csv"), output)
    
    print(f"\nГрафики сохранены в {output}")


if __name__ == "__main__":
    main()
