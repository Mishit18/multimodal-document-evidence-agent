import re
import unicodedata
from collections.abc import Callable, Iterable
from typing import TypeVar

T = TypeVar("T")
_SPACE = re.compile(r"\s+")


def normalized_content(text: str) -> str:
    return _SPACE.sub(" ", unicodedata.normalize("NFKC", text).casefold()).strip()


def deduplicate_by_content(items: Iterable[T], content: Callable[[T], str]) -> list[T]:
    result = []
    seen = set()
    for item in items:
        key = normalized_content(content(item))
        if key and key not in seen:
            result.append(item)
            seen.add(key)
    return result
