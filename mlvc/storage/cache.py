import json
from typing import Any

import redis as redis_lib

from mlvc.exceptions import MLVCError


class Cache:
    def __init__(self, url: str):
        self._client = redis_lib.from_url(url, decode_responses=True)

    @classmethod
    def from_config(cls) -> "Cache":
        from mlvc.config import settings
        return cls(url=settings.redis_url)

    def get(self, key: str) -> Any | None:
        val = self._client.get(key)
        return json.loads(val) if val is not None else None

    def set(self, key: str, value: Any, ttl: int = 300) -> None:
        self._client.setex(key, ttl, json.dumps(value))

    def delete(self, key: str) -> None:
        self._client.delete(key)
