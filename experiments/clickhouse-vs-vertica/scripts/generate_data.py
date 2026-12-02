import argparse
import csv
import os
import random
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import date
from pathlib import Path

from config import COLUMNS, DATA_DIR, env_int, ensure_result_dirs
from events import make_event


def generate_part(args: tuple[int, int, int, int, str, int]) -> tuple[
    str, int, int]:
    part_index, start_id, rows, seed, output_dir, days = args
    rng = random.Random(seed + part_index)
    start_date = date.fromisoformat(os.getenv("DATA_START_DATE", "2026-01-01"))
    output_path = Path(output_dir) / f"part-{part_index:04d}.csv"
    
    with output_path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(COLUMNS)
        for offset in range(rows):
            writer.writerow(
                make_event(start_id + offset, rng, start_date, days)
            )
    
    return str(output_path), rows, output_path.stat().st_size


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Параллельная генерация событий просмотров"
    )
    parser.add_argument("--rows", type=int, default=10_000_000)
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 4)
    parser.add_argument("--parts", type=int, default=8)
    parser.add_argument("--seed", type=int, default=env_int("DATA_SEED", 42))
    parser.add_argument("--days", type=int, default=env_int("DATA_DAYS", 90))
    parser.add_argument("--output", type=Path, default=DATA_DIR)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.rows <= 0 or args.parts <= 0 or args.workers <= 0 or args.days <= 0:
        raise SystemExit("rows, parts, workers и days должны быть больше нуля")
    
    ensure_result_dirs()
    args.output.mkdir(parents=True, exist_ok=True)
    
    counts = [args.rows // args.parts] * args.parts
    for index in range(args.rows % args.parts):
        counts[index] += 1
    
    jobs = []
    start_id = 1
    for index, count in enumerate(counts):
        jobs.append(
            (index, start_id, count, args.seed, str(args.output), args.days)
        )
        start_id += count
    
    print(
        f"Генерация {args.rows:,} событий в {args.parts} файлах; процессов: {min(args.workers, args.parts)}"
    )
    generated_rows = 0
    generated_bytes = 0
    with ProcessPoolExecutor(
        max_workers=min(args.workers, args.parts)
    ) as executor:
        futures = [executor.submit(generate_part, job) for job in jobs]
        for future in as_completed(futures):
            path, rows, size = future.result()
            generated_rows += rows
            generated_bytes += size
            print(
                f"Готово: {Path(path).name}: {rows:,} строк, {size / 1024 / 1024:.1f} MiB"
            )
    
    print(
        f"Всего: {generated_rows:,} строк, {generated_bytes / 1024 / 1024:.1f} MiB"
    )
    print(f"Каталог: {args.output.resolve()}")


if __name__ == "__main__":
    main()
