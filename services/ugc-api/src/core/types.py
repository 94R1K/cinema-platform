from typing import Annotated

from pydantic import StringConstraints

ReviewText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=10_000,
    ),
]
