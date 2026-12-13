"""Limits how often one person can start a scan, because every scan starts a browser."""

import time
from collections import deque

WINDOW_SECONDS = 60


class Throttle:
    """Remembers the recent requests of each address, in memory."""

    def __init__(self, limit: int):
        self.limit = limit
        self._recent: dict[str, deque[float]] = {}

    def allows(self, address: str) -> bool:
        current = time.monotonic()
        # Forget old requests of everybody, so that the memory does not fill up.
        for key, times in list(self._recent.items()):
            while times and times[0] <= current - WINDOW_SECONDS:
                times.popleft()
            if not times:
                del self._recent[key]

        times = self._recent.setdefault(address, deque())
        if len(times) >= self.limit:
            return False
        times.append(current)
        return True
