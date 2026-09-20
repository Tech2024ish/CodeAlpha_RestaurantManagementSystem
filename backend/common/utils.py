from typing import TypeVar

T = TypeVar("T")


def require(value: T | None, message: str = "Required value is missing") -> T:
    if value is None:
        raise ValueError(message)
    return value
