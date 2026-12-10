"""Bounded per-process registration limiter for the single gateway instance.

Use the authenticated transport peer, never arbitrary forwarding headers. Limits are
operator configuration; multi-process gateway scaling needs a shared limiter.
"""
from math import ceil
from time import monotonic


class RegistrationRateLimiter:
    def __init__(self, limit: int = 10, window: int = 60, max_clients: int = 10000) -> None:
        if min(limit, window, max_clients) < 1:
            raise ValueError("Rate limit configuration must be positive")
        self.limit = limit
        self.window = window
        self.max_clients = max_clients
        self._clients: dict[str, tuple[float, float]] = {}

    def retry_after(self, peer: str) -> int:
        now = monotonic()
        expired = [k for k, (last, _) in self._clients.items() if now - last >= self.window]
        for key in expired:
            del self._clients[key]
        if peer not in self._clients:
            if len(self._clients) >= self.max_clients:
                return self.window
            self._clients[peer] = (now, float(self.limit))
        last, tokens = self._clients[peer]
        tokens = min(float(self.limit), tokens + (now - last) * self.limit / self.window)
        if tokens < 1:
            self._clients[peer] = (now, tokens)
            return max(1, ceil((1 - tokens) * self.window / self.limit))
        self._clients[peer] = (now, tokens - 1)
        return 0
