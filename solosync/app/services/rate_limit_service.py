from collections import defaultdict, deque
from time import monotonic


class RateLimiter:
    def __init__(self, max_requests: int = 100, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._requests: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = monotonic()
        request_times = self._requests[key]

        while request_times and now - request_times[0] >= self.window_seconds:
            request_times.popleft()

        if len(request_times) >= self.max_requests:
            return False

        request_times.append(now)
        return True


rate_limiter = RateLimiter(max_requests=100, window_seconds=60)
