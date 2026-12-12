import os
from dataclasses import dataclass
from pathlib import Path
from typing import Self


@dataclass(frozen=True, slots=True)
class Settings:
    mongo_uri: str
    mongo_database: str
    postgres_dsn: str
    users_count: int
    movies_count: int
    ratings_count: int
    reviews_count: int
    review_votes_count: int
    bookmarks_count: int
    batch_size: int
    benchmark_operations: int
    benchmark_concurrency: int
    benchmark_warmup: int
    random_seed: int
    results_dir: Path

    @classmethod
    def from_env(cls) -> Self:
        settings = cls(
            mongo_uri=os.getenv(
                "MONGO_URI", "mongodb://localhost:27017/?retryWrites=false"
            ),
            mongo_database=os.getenv("MONGO_DATABASE", "ugc_benchmark"),
            postgres_dsn=os.getenv(
                "POSTGRES_DSN",
                "postgresql+asyncpg://benchmark:benchmark@localhost:5432/ugc_benchmark",
            ),
            users_count=int(os.getenv("USERS_COUNT", "1000000")),
            movies_count=int(os.getenv("MOVIES_COUNT", "100000")),
            ratings_count=int(os.getenv("DATASET_RATINGS", "5000000")),
            reviews_count=int(os.getenv("DATASET_REVIEWS", "1000000")),
            review_votes_count=int(os.getenv("DATASET_REVIEW_VOTES", "3000000")),
            bookmarks_count=int(os.getenv("DATASET_BOOKMARKS", "1000000")),
            batch_size=int(os.getenv("BATCH_SIZE", "5000")),
            benchmark_operations=int(os.getenv("BENCHMARK_OPERATIONS", "2000")),
            benchmark_concurrency=int(os.getenv("BENCHMARK_CONCURRENCY", "20")),
            benchmark_warmup=int(os.getenv("BENCHMARK_WARMUP", "200")),
            random_seed=int(os.getenv("RANDOM_SEED", "42")),
            results_dir=Path(os.getenv("RESULTS_DIR", "results")),
        )
        settings.validate()
        return settings

    def validate(self) -> None:
        positive = {
            "USERS_COUNT": self.users_count,
            "MOVIES_COUNT": self.movies_count,
            "BATCH_SIZE": self.batch_size,
            "BENCHMARK_OPERATIONS": self.benchmark_operations,
            "BENCHMARK_CONCURRENCY": self.benchmark_concurrency,
        }
        non_negative = {
            "DATASET_RATINGS": self.ratings_count,
            "DATASET_REVIEWS": self.reviews_count,
            "DATASET_REVIEW_VOTES": self.review_votes_count,
            "DATASET_BOOKMARKS": self.bookmarks_count,
            "BENCHMARK_WARMUP": self.benchmark_warmup,
        }
        for name, value in positive.items():
            if value <= 0:
                raise ValueError(f"{name} must be greater than zero")
        for name, value in non_negative.items():
            if value < 0:
                raise ValueError(f"{name} must be zero or greater")
        if self.reviews_count == 0 and self.review_votes_count > 0:
            raise ValueError("DATASET_REVIEW_VOTES must be 0 when DATASET_REVIEWS is 0")
        if self.review_votes_count > self.users_count * self.reviews_count:
            raise ValueError("There are not enough unique user/review pairs for votes")
        if self.ratings_count > self.users_count * self.movies_count:
            raise ValueError("There are not enough unique user/movie pairs for ratings")
        if self.bookmarks_count > self.users_count * self.movies_count:
            raise ValueError(
                "There are not enough unique user/movie pairs for bookmarks"
            )
