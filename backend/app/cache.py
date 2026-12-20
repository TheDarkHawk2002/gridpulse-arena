from collections import OrderedDict
from typing import TypeVar

K = TypeVar("K")
V = TypeVar("V")


class BoundedLRUCache(OrderedDict[K, V]):
    """Simple bounded LRU cache preventing unbounded RAM growth in long-running FastAPI workers."""

    def __init__(self, maxsize: int = 32):
        super().__init__()
        self.maxsize = max(1, maxsize)

    def get_item(self, key: K) -> V | None:
        if key not in self:
            return None
        self.move_to_end(key)
        return self[key]

    def set_item(self, key: K, value: V) -> None:
        self[key] = value
        self.move_to_end(key)
        while len(self) > self.maxsize:
            self.popitem(last=False)
