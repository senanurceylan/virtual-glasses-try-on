"""Basit güvenlik önlemleri: yorum gönderme hız sınırı ve güvenlik başlıkları.

Hız sınırı yalnızca bellekte tutulur; IP adresi veri tabanına yazılmaz ve kalıcı saklanmaz.
"""

import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import HTTPException, Request

from app.config import get_settings


class RateLimiter:
    def __init__(self, limit: int, window_seconds: float = 60.0) -> None:
        self.limit = limit
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            hits = self._hits[key]
            while hits and now - hits[0] > self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return False
            hits.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


review_limiter = RateLimiter(get_settings().review_rate_limit_per_minute)


def limit_review_posts(request: Request) -> None:
    client = request.client.host if request.client else "unknown"
    if not review_limiter.check(client):
        raise HTTPException(status_code=429, detail="Çok fazla değerlendirme gönderildi; lütfen biraz sonra tekrar deneyin.")


SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}
