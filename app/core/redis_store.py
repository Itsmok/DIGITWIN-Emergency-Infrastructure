"""
DIGITWIN: Distributed Redis Coordination Store
Supports shared cross-worker rate limiting, login brute-force lockouts,
and fast token-revocation lookups with fail-closed strict-mode verification.
"""

import logging
from typing import Any, Optional

logger = logging.getLogger("digitwin.redis")

try:
    import redis as redis_lib
    REDIS_PACKAGE_AVAILABLE = True
except Exception:
    redis_lib = None
    REDIS_PACKAGE_AVAILABLE = False


class SharedSecurityStore:
    """
    Wraps Redis operations for cross-worker rate limiting, account lockout,
    and JTI revocation caching. Allows clean dependency injection for tests.
    """

    def __init__(self, client: Optional[Any] = None, url: str = ""):
        self.url = url.strip()
        self._client = client

    def is_enabled(self) -> bool:
        return self._client is not None

    def connect(self, timeout_seconds: float = 2.0) -> Any:
        if self._client is not None:
            return self._client
        if not self.url:
            return None
        if not REDIS_PACKAGE_AVAILABLE or redis_lib is None:
            raise RuntimeError("REDIS_URL is set but Python 'redis' package is not installed.")
        client = redis_lib.Redis.from_url(
            self.url,
            decode_responses=True,
            socket_connect_timeout=timeout_seconds,
            socket_timeout=timeout_seconds,
        )
        client.ping()
        self._client = client
        return self._client

    def ping(self) -> bool:
        if self._client is None:
            if self.url:
                self.connect()
            else:
                return False
        return bool(self._client.ping())

    def check_rate_limit(self, client_key: str, max_rpm: int, window_seconds: int = 60) -> Optional[int]:
        """
        Increments shared counter for client_key.
        Returns None when allowed, or Retry-After seconds (>= 1) when throttled.
        """
        if self._client is None:
            return None
        key = f"digitwin:rl:{client_key}"
        count = int(self._client.incr(key))
        if count == 1:
            self._client.expire(key, window_seconds)
        if count > max_rpm:
            ttl = int(self._client.ttl(key) or window_seconds)
            return max(1, ttl)
        return None

    def check_login_locked(self, identity_key: str) -> Optional[int]:
        """Returns remaining lockout seconds if locked in shared store, else None."""
        if self._client is None:
            return None
        lock_key = f"digitwin:lock:{identity_key}"
        if not self._client.get(lock_key):
            return None
        ttl = int(self._client.ttl(lock_key) or 1)
        return max(1, ttl)

    def record_login_failure(
        self,
        identity_key: str,
        max_failures: int = 5,
        window_seconds: int = 300,
        lockout_seconds: int = 60,
    ) -> Optional[int]:
        """Records failed login in Redis and sets shared lockout TTL on threshold breach."""
        if self._client is None:
            return None
        fail_key = f"digitwin:fail:{identity_key}"
        failures = int(self._client.incr(fail_key))
        if failures == 1:
            self._client.expire(fail_key, window_seconds)
        if failures >= max_failures:
            lock_key = f"digitwin:lock:{identity_key}"
            self._client.setex(lock_key, lockout_seconds, "1")
            return lockout_seconds
        return None

    def clear_login_failures(self, identity_key: str) -> None:
        if self._client is None:
            return
        self._client.delete(f"digitwin:fail:{identity_key}")
        self._client.delete(f"digitwin:lock:{identity_key}")

    def cache_revoked_jti(self, jti: str, expires_at: int, now_ts: int) -> None:
        if self._client is None or not jti:
            return
        ttl = max(1, int(expires_at) - int(now_ts))
        self._client.setex(f"digitwin:revoked:{jti}", ttl, "1")

    def is_jti_cached_revoked(self, jti: str) -> bool:
        if self._client is None or not jti:
            return False
        return bool(self._client.get(f"digitwin:revoked:{jti}"))
