"""Basit güvenlik önlemleri: hız sınırları, CSRF için Origin denetimi ve güvenlik başlıkları.

Hız sınırı yalnızca bellekte tutulur; IP adresi veri tabanına yazılmaz ve kalıcı saklanmaz.
"""

import time
from collections import defaultdict, deque
from threading import Lock
from urllib.parse import urlsplit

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
# Giriş/kayıt denemeleri: parola tahmin saldırılarını yavaşlatır.
auth_limiter = RateLimiter(get_settings().auth_rate_limit_per_minute)


def _client(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def limit_review_posts(request: Request) -> None:
    if not review_limiter.check(_client(request)):
        raise HTTPException(status_code=429, detail="Çok fazla değerlendirme gönderildi; lütfen biraz sonra tekrar deneyin.")


def limit_auth_attempts(request: Request) -> None:
    if not auth_limiter.check(_client(request)):
        raise HTTPException(status_code=429, detail="Çok fazla deneme yapıldı; lütfen bir dakika sonra tekrar deneyin.")


UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def cross_origin_write(request: Request) -> bool:
    """Durum değiştiren istek başka bir siteden mi geliyor? (CSRF için ikinci savunma hattı; ilki SameSite=Strict)

    Tarayıcılar POST/PUT/PATCH/DELETE isteklerinde Origin başlığını gönderir. Başlık varsa ve Host ile
    eşleşmiyorsa istek reddedilir. Origin göndermeyen istemciler (curl, testler) çerez taşımadıkça oturum açamaz.
    """
    if request.method not in UNSAFE_METHODS:
        return False
    origin = request.headers.get("origin")
    if not origin:
        return False
    if origin == "null":
        return True
    return urlsplit(origin).netloc != request.headers.get("host", "")


SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}
