import time
from collections import defaultdict, deque


class SlidingWindowRateLimiter:
    """In-memory per-sender and group-wide rate limiter (60-second window)."""

    def __init__(self, per_sender_per_min: int, per_group_per_min: int) -> None:
        self.per_sender = per_sender_per_min
        self.per_group = per_group_per_min
        self._sender_hits: dict[str, deque[float]] = defaultdict(deque)
        self._group_hits: dict[str, deque[float]] = defaultdict(deque)

    def _prune(self, bucket: deque[float], now: float, window: float = 60.0) -> None:
        while bucket and now - bucket[0] > window:
            bucket.popleft()

    def allow(self, group_id: str, sender_id: str) -> tuple[bool, str]:
        now = time.monotonic()
        s_bucket = self._sender_hits[sender_id]
        g_bucket = self._group_hits[group_id]

        self._prune(s_bucket, now)
        self._prune(g_bucket, now)

        if len(s_bucket) >= self.per_sender:
            return False, "sender_rate_limit"
        if len(g_bucket) >= self.per_group:
            return False, "group_rate_limit"

        s_bucket.append(now)
        g_bucket.append(now)
        return True, "ok"
