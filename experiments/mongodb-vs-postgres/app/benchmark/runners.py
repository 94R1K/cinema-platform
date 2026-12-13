import random
from datetime import UTC, datetime

from beanie.operators import Set
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.data.generator import unique_pair
from app.db.mongo import MongoDatabase
from app.db.postgres import PostgresDatabase
from app.models.mongo import (
    BookmarkDocument,
    RatingDocument,
    ReviewDocument,
    ReviewVoteDocument,
)
from app.models.postgres import Bookmark, Rating, Review, ReviewVote
from app.settings import Settings


class MongoRunner:
    backend = "mongodb-beanie"

    def __init__(
        self, database: MongoDatabase, settings: Settings, run_token: int
    ) -> None:
        self.database = database
        self.settings = settings
        self.run_token = run_token

    def _values(self, operation_index: int) -> tuple[int, int, int, int, datetime]:
        rng = random.Random(self.settings.random_seed + 100_003 + operation_index)
        return (
            rng.randint(1, self.settings.users_count),
            rng.randint(1, self.settings.movies_count),
            rng.randint(1, max(1, self.settings.reviews_count)),
            rng.randint(0, 10),
            datetime.now(UTC),
        )

    async def list_user_ratings(self, operation_index: int) -> None:
        user_id, _, _, _, _ = self._values(operation_index)
        await (
            RatingDocument.find(RatingDocument.user_id == user_id)
            .sort(-RatingDocument.updated_at)
            .limit(20)
            .to_list()
        )

    async def movie_rating_stats(self, operation_index: int) -> None:
        _, movie_id, _, _, _ = self._values(operation_index)
        await RatingDocument.aggregate(
            [
                {"$match": {"movie_id": movie_id}},
                {
                    "$group": {
                        "_id": None,
                        "ratings_count": {"$sum": 1},
                        "average_rating": {"$avg": "$rating"},
                    }
                },
            ]
        ).to_list()

    async def list_movie_reviews(self, operation_index: int) -> None:
        _, movie_id, _, _, _ = self._values(operation_index)
        await (
            ReviewDocument.find(ReviewDocument.movie_id == movie_id)
            .sort(-ReviewDocument.created_at)
            .limit(20)
            .to_list()
        )

    async def review_vote_counts(self, operation_index: int) -> None:
        _, _, review_id, _, _ = self._values(operation_index)
        await ReviewVoteDocument.aggregate(
            [
                {"$match": {"review_id": review_id}},
                {"$group": {"_id": "$vote", "votes_count": {"$sum": 1}}},
            ]
        ).to_list()

    async def list_user_bookmarks(self, operation_index: int) -> None:
        user_id, _, _, _, _ = self._values(operation_index)
        await (
            BookmarkDocument.find(BookmarkDocument.user_id == user_id)
            .sort(-BookmarkDocument.created_at)
            .limit(20)
            .to_list()
        )

    async def upsert_rating(self, operation_index: int) -> None:
        user_id, movie_id = unique_pair("ratings", operation_index, self.settings)
        _, _, _, rating, now = self._values(operation_index)
        await RatingDocument.find_one(
            RatingDocument.user_id == user_id,
            RatingDocument.movie_id == movie_id,
        ).upsert(
            Set({RatingDocument.rating: rating, RatingDocument.updated_at: now}),
            on_insert=RatingDocument(
                user_id=user_id,
                movie_id=movie_id,
                rating=rating,
                created_at=now,
                updated_at=now,
            ),
        )

    async def upsert_review_vote(self, operation_index: int) -> None:
        user_id, review_id = unique_pair("review_votes", operation_index, self.settings)
        _, _, _, _, now = self._values(operation_index)
        vote = 1 if operation_index % 5 else -1
        await ReviewVoteDocument.find_one(
            ReviewVoteDocument.user_id == user_id,
            ReviewVoteDocument.review_id == review_id,
        ).upsert(
            Set({ReviewVoteDocument.vote: vote, ReviewVoteDocument.updated_at: now}),
            on_insert=ReviewVoteDocument(
                user_id=user_id,
                review_id=review_id,
                vote=vote,
                created_at=now,
                updated_at=now,
            ),
        )

    async def upsert_bookmark(self, operation_index: int) -> None:
        user_id, movie_id = unique_pair("bookmarks", operation_index, self.settings)
        _, _, _, _, now = self._values(operation_index)
        await BookmarkDocument.find_one(
            BookmarkDocument.user_id == user_id,
            BookmarkDocument.movie_id == movie_id,
        ).upsert(
            Set({BookmarkDocument.updated_at: now}),
            on_insert=BookmarkDocument(
                user_id=user_id,
                movie_id=movie_id,
                created_at=now,
                updated_at=now,
            ),
        )

    async def create_review(self, operation_index: int) -> None:
        rng = random.Random(self.settings.random_seed + 700_001 + operation_index)
        now = datetime.now(UTC)
        await ReviewDocument(
            id=self.run_token + operation_index,
            user_id=rng.randint(1, self.settings.users_count),
            movie_id=rng.randint(1, self.settings.movies_count),
            body=f"New benchmark review {operation_index}",
            created_at=now,
            updated_at=now,
        ).insert()

    async def update_review(self, operation_index: int) -> None:
        _, _, review_id, _, now = self._values(operation_index)
        await ReviewDocument.find_one(ReviewDocument.id == review_id).update(
            Set(
                {
                    ReviewDocument.body: f"Updated benchmark review {operation_index}",
                    ReviewDocument.updated_at: now,
                }
            )
        )


class PostgresRunner:
    backend = "postgresql-sqlalchemy"

    def __init__(
        self, database: PostgresDatabase, settings: Settings, run_token: int
    ) -> None:
        self.database = database
        self.settings = settings
        self.run_token = run_token

    def _values(self, operation_index: int) -> tuple[int, int, int, int, datetime]:
        rng = random.Random(self.settings.random_seed + 100_003 + operation_index)
        return (
            rng.randint(1, self.settings.users_count),
            rng.randint(1, self.settings.movies_count),
            rng.randint(1, max(1, self.settings.reviews_count)),
            rng.randint(0, 10),
            datetime.now(UTC),
        )

    async def list_user_ratings(self, operation_index: int) -> None:
        user_id, _, _, _, _ = self._values(operation_index)
        async with self.database.sessions() as session:
            await session.execute(
                select(Rating)
                .where(Rating.user_id == user_id)
                .order_by(Rating.updated_at.desc())
                .limit(20)
            )

    async def movie_rating_stats(self, operation_index: int) -> None:
        _, movie_id, _, _, _ = self._values(operation_index)
        async with self.database.sessions() as session:
            await session.execute(
                select(func.count(Rating.id), func.avg(Rating.rating)).where(
                    Rating.movie_id == movie_id
                )
            )

    async def list_movie_reviews(self, operation_index: int) -> None:
        _, movie_id, _, _, _ = self._values(operation_index)
        async with self.database.sessions() as session:
            await session.execute(
                select(Review)
                .where(Review.movie_id == movie_id)
                .order_by(Review.created_at.desc())
                .limit(20)
            )

    async def review_vote_counts(self, operation_index: int) -> None:
        _, _, review_id, _, _ = self._values(operation_index)
        async with self.database.sessions() as session:
            await session.execute(
                select(ReviewVote.vote, func.count(ReviewVote.id))
                .where(ReviewVote.review_id == review_id)
                .group_by(ReviewVote.vote)
            )

    async def list_user_bookmarks(self, operation_index: int) -> None:
        user_id, _, _, _, _ = self._values(operation_index)
        async with self.database.sessions() as session:
            await session.execute(
                select(Bookmark)
                .where(Bookmark.user_id == user_id)
                .order_by(Bookmark.created_at.desc())
                .limit(20)
            )

    async def upsert_rating(self, operation_index: int) -> None:
        user_id, movie_id = unique_pair("ratings", operation_index, self.settings)
        _, _, _, rating, now = self._values(operation_index)
        statement = pg_insert(Rating).values(
            user_id=user_id,
            movie_id=movie_id,
            rating=rating,
            created_at=now,
            updated_at=now,
        )
        statement = statement.on_conflict_do_update(
            index_elements=[Rating.user_id, Rating.movie_id],
            set_={"rating": rating, "updated_at": now},
        )
        async with self.database.sessions.begin() as session:
            await session.execute(statement)

    async def upsert_review_vote(self, operation_index: int) -> None:
        user_id, review_id = unique_pair("review_votes", operation_index, self.settings)
        _, _, _, _, now = self._values(operation_index)
        vote = 1 if operation_index % 5 else -1
        statement = pg_insert(ReviewVote).values(
            user_id=user_id,
            review_id=review_id,
            vote=vote,
            created_at=now,
            updated_at=now,
        )
        statement = statement.on_conflict_do_update(
            index_elements=[ReviewVote.user_id, ReviewVote.review_id],
            set_={"vote": vote, "updated_at": now},
        )
        async with self.database.sessions.begin() as session:
            await session.execute(statement)

    async def upsert_bookmark(self, operation_index: int) -> None:
        user_id, movie_id = unique_pair("bookmarks", operation_index, self.settings)
        _, _, _, _, now = self._values(operation_index)
        statement = pg_insert(Bookmark).values(
            user_id=user_id,
            movie_id=movie_id,
            created_at=now,
            updated_at=now,
        )
        statement = statement.on_conflict_do_update(
            index_elements=[Bookmark.user_id, Bookmark.movie_id],
            set_={"updated_at": now},
        )
        async with self.database.sessions.begin() as session:
            await session.execute(statement)

    async def create_review(self, operation_index: int) -> None:
        rng = random.Random(self.settings.random_seed + 700_001 + operation_index)
        now = datetime.now(UTC)
        async with self.database.sessions.begin() as session:
            session.add(
                Review(
                    id=self.run_token + operation_index,
                    user_id=rng.randint(1, self.settings.users_count),
                    movie_id=rng.randint(1, self.settings.movies_count),
                    body=f"New benchmark review {operation_index}",
                    created_at=now,
                    updated_at=now,
                )
            )

    async def update_review(self, operation_index: int) -> None:
        _, _, review_id, _, now = self._values(operation_index)
        async with self.database.sessions.begin() as session:
            await session.execute(
                update(Review)
                .where(Review.id == review_id)
                .values(
                    body=f"Updated benchmark review {operation_index}",
                    updated_at=now,
                )
            )


SCENARIOS: list[tuple[str, str]] = [
    ("list_user_ratings", "Чтение последних оценок пользователя"),
    ("movie_rating_stats", "Количество и средняя оценка фильма"),
    ("list_movie_reviews", "Последние рецензии фильма"),
    ("review_vote_counts", "Подсчет лайков и дизлайков рецензии"),
    ("list_user_bookmarks", "Закладки пользователя"),
    ("upsert_rating", "Создание/изменение оценки"),
    ("upsert_review_vote", "Создание/изменение голоса за рецензию"),
    ("upsert_bookmark", "Создание/обновление закладки"),
    ("create_review", "Создание новой рецензии"),
    ("update_review", "Изменение текста рецензии"),
]
