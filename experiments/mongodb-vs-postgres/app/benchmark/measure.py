import asyncio
import math
import time
from collections.abc import Awaitable, Callable
from typing import Any

from app.benchmark.runners import SCENARIOS

Operation = Callable[[int], Awaitable[None]]


def percentile(values: list[float], quantile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, math.ceil(quantile * len(ordered)) - 1)
    return ordered[index]


async def measure_scenario(
    operation: Operation,
    *,
    operations: int,
    concurrency: int,
    start_index: int = 0,
) -> dict[str, Any]:
    latencies_ms: list[float] = []
    errors: list[str] = []
    completed = 0
    lock = asyncio.Lock()

    async def worker(worker_id: int) -> None:
        nonlocal completed
        for offset in range(worker_id, operations, concurrency):
            operation_index = start_index + offset
            started_at = time.perf_counter()
            try:
                await operation(operation_index)
            except Exception as exc:  # noqa: BLE001
                async with lock:
                    errors.append(f"{type(exc).__name__}: {exc}")
            else:
                latency = (time.perf_counter() - started_at) * 1000
                async with lock:
                    latencies_ms.append(latency)
                    completed += 1

    started_at = time.perf_counter()
    await asyncio.gather(*(worker(worker_id) for worker_id in range(concurrency)))
    elapsed = time.perf_counter() - started_at
    errors_count = operations - completed

    return {
        "operations": operations,
        "successful_operations": completed,
        "errors": errors_count,
        "duration_seconds": round(elapsed, 4),
        "throughput_ops_per_sec": round(completed / elapsed, 2) if elapsed else 0.0,
        "latency_avg_ms": round(sum(latencies_ms) / len(latencies_ms), 3)
        if latencies_ms
        else 0.0,
        "latency_p50_ms": round(percentile(latencies_ms, 0.50), 3),
        "latency_p95_ms": round(percentile(latencies_ms, 0.95), 3),
        "latency_p99_ms": round(percentile(latencies_ms, 0.99), 3),
        "latency_max_ms": round(max(latencies_ms), 3) if latencies_ms else 0.0,
        "error_samples": errors[:5],
    }


async def run_runner(
    runner: Any,
    *,
    operations: int,
    concurrency: int,
    warmup: int,
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for scenario_name, description in SCENARIOS:
        operation = getattr(runner, scenario_name)
        if warmup:
            await measure_scenario(
                operation,
                operations=warmup,
                concurrency=concurrency,
                start_index=operations,
            )
        metrics = await measure_scenario(
            operation,
            operations=operations,
            concurrency=concurrency,
            start_index=0,
        )
        results.append(
            {
                "scenario": scenario_name,
                "description": description,
                **metrics,
            }
        )
        print(
            f"{runner.backend:24} {scenario_name:24} "
            f"p95={metrics['latency_p95_ms']:>8.3f} ms  "
            f"throughput={metrics['throughput_ops_per_sec']:>10.2f} op/s  "
            f"errors={metrics['errors']}"
        )
    return results
