import math
import random
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

from app.settings import Settings

Record = dict[str, Any]


def _permutation_parameters(size: int, seed: int) -> tuple[int, int]:
    if size <= 1:
        return 1, 0
    stride = (seed % (size - 1)) + 1
    while math.gcd(stride, size) != 1:
        stride += 1
        if stride >= size:
            stride = 1
    return stride, (seed * 104729) % size


def unique_pair(kind: str, index: int, settings: Settings) -> tuple[int, int]:
    if kind == "ratings":
        pair_space = settings.users_count * settings.movies_count
        seed_offset = 11
        second_dimension = settings.movies_count
    elif kind == "review_votes":
        pair_space = settings.users_count * settings.reviews_count
        seed_offset = 37
        second_dimension = settings.reviews_count
    elif kind == "bookmarks":
        pair_space = settings.users_count * settings.movies_count
        seed_offset = 53
        second_dimension = settings.movies_count
    else:
        raise ValueError(f"Unsupported unique pair kind: {kind}")

    count_by_kind = {
        "ratings": settings.ratings_count,
        "review_votes": settings.review_votes_count,
        "bookmarks": settings.bookmarks_count,
    }
    count = count_by_kind[kind]
    if count <= 0:
        raise ValueError(f"Dataset {kind} is empty")
    stride, offset = _permutation_parameters(
        pair_space, settings.random_seed + seed_offset
    )
    pair = ((index % count) * stride + offset) % pair_space
    return pair // second_dimension + 1, pair % second_dimension + 1


def iter_records(kind: str, count: int, settings: Settings) -> Iterator[Record]:
    seed_offsets = {
        "ratings": 11,
        "reviews": 23,
        "review_votes": 37,
        "bookmarks": 53,
    }
    if kind not in seed_offsets:
        raise ValueError(f"Unknown dataset kind: {kind}")

    rng = random.Random(settings.random_seed + seed_offsets[kind])
    epoch = datetime(2025, 1, 1, tzinfo=UTC)

    if kind == "ratings":
        pair_space = settings.users_count * settings.movies_count
        stride, offset = _permutation_parameters(pair_space, settings.random_seed + 11)
        for index in range(count):
            pair = (index * stride + offset) % pair_space
            user_id = pair // settings.movies_count + 1
            movie_id = pair % settings.movies_count + 1
            created_at = epoch + timedelta(seconds=rng.randrange(0, 60 * 60 * 24 * 730))
            yield {
                "user_id": user_id,
                "movie_id": movie_id,
                "rating": rng.randint(0, 10),
                "created_at": created_at,
                "updated_at": created_at,
            }
        return

    if kind == "reviews":
        for review_id in range(1, count + 1):
            created_at = epoch + timedelta(seconds=rng.randrange(0, 60 * 60 * 24 * 730))
            yield {
                "id": review_id,
                "user_id": rng.randint(1, settings.users_count),
                "movie_id": rng.randint(1, settings.movies_count),
                "body": f"Synthetic review {review_id}. "
                + "The film has an interesting story, strong performances, and memorable scenes. "
                * rng.randint(1, 4),
                "created_at": created_at,
                "updated_at": created_at,
            }
        return

    if kind == "review_votes":
        pair_space = settings.users_count * settings.reviews_count
        stride, offset = _permutation_parameters(pair_space, settings.random_seed + 37)
        for index in range(count):
            pair = (index * stride + offset) % pair_space
            user_id = pair // settings.reviews_count + 1
            review_id = pair % settings.reviews_count + 1
            created_at = epoch + timedelta(seconds=rng.randrange(0, 60 * 60 * 24 * 730))
            yield {
                "user_id": user_id,
                "review_id": review_id,
                "vote": 1 if rng.random() < 0.78 else -1,
                "created_at": created_at,
                "updated_at": created_at,
            }
        return

    pair_space = settings.users_count * settings.movies_count
    stride, offset = _permutation_parameters(pair_space, settings.random_seed + 53)
    for index in range(count):
        pair = (index * stride + offset) % pair_space
        user_id = pair // settings.movies_count + 1
        movie_id = pair % settings.movies_count + 1
        created_at = epoch + timedelta(seconds=rng.randrange(0, 60 * 60 * 24 * 730))
        yield {
            "user_id": user_id,
            "movie_id": movie_id,
            "created_at": created_at,
            "updated_at": created_at,
        }


def dataset_plan(settings: Settings) -> list[tuple[str, int]]:
    return [
        ("ratings", settings.ratings_count),
        ("reviews", settings.reviews_count),
        ("review_votes", settings.review_votes_count),
        ("bookmarks", settings.bookmarks_count),
    ]
