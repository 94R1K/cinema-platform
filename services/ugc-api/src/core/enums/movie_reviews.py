from enum import StrEnum


class ReviewVoteType(StrEnum):
    LIKE = "like"
    DISLIKE = "dislike"


class ReviewSortBy(StrEnum):
    PUBLISHED_AT = "published_at"
    LIKES_COUNT = "likes_count"
    DISLIKES_COUNT = "dislikes_count"
    RATING = "rating"


class SortOrder(StrEnum):
    ASC = "asc"
    DESC = "desc"
