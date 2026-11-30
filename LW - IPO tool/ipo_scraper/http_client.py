"""Throttled, retrying, caching HTTP client for SEC endpoints."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
import time
from pathlib import Path

import requests

from .config import ScraperConfig

log = logging.getLogger(__name__)

RETRY_STATUS = {403, 429, 500, 502, 503, 504}


class SECRequestError(RuntimeError):
    pass


class SECNotFound(SECRequestError):
    pass


class SECClient:
    """Small wrapper around ``requests`` that respects SEC fair-access rules.

    * one global throttle (default 8 req/s, SEC limit is 10 req/s)
    * exponential back-off on 403/429/5xx, honouring ``Retry-After``
    * on-disk cache keyed by URL (archive documents never expire,
      JSON API responses expire after ``api_cache_ttl_hours``)
    """

    def __init__(self, config: ScraperConfig | None = None):
        self.config = config or ScraperConfig()
        self.user_agent = self.config.resolved_user_agent()
        self.session = requests.Session()
        self.session.headers.update(
            {"User-Agent": self.user_agent, "Accept-Encoding": "gzip, deflate"}
        )
        self.cache_dir = Path(self.config.cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._last_request = 0.0
        self.stats = {"network": 0, "cache": 0}

    # ------------------------------------------------------------------ utils
    def _throttle(self) -> None:
        min_interval = 1.0 / max(self.config.max_requests_per_second, 0.1)
        with self._lock:
            wait = min_interval - (time.monotonic() - self._last_request)
            if wait > 0:
                time.sleep(wait)
            self._last_request = time.monotonic()

    def _cache_path(self, url: str) -> Path:
        digest = hashlib.sha256(url.encode()).hexdigest()
        return self.cache_dir / digest[:2] / f"{digest}.bin"

    def _ttl_for(self, url: str) -> float | None:
        if "data.sec.gov" in url:
            return self.config.api_cache_ttl_hours
        return None  # archives are immutable

    # ---------------------------------------------------------------- public
    def get_bytes(self, url: str, use_cache: bool = True) -> bytes:
        path = self._cache_path(url)
        ttl = self._ttl_for(url)
        if use_cache and path.exists():
            age_h = (time.time() - path.stat().st_mtime) / 3600
            if ttl is None or age_h < ttl:
                self.stats["cache"] += 1
                return path.read_bytes()

        last_err: Exception | None = None
        for attempt in range(self.config.max_retries + 1):
            backoff = min(2 ** attempt, 60)
            self._throttle()
            try:
                resp = self.session.get(url, timeout=self.config.timeout)
            except (requests.ConnectionError, requests.Timeout) as exc:
                last_err = exc
                log.warning("Network error on %s (%s); retry in %ss", url, exc, backoff)
                time.sleep(backoff)
                continue
            self.stats["network"] += 1
            if resp.status_code == 200:
                path.parent.mkdir(parents=True, exist_ok=True)
                tmp = path.with_suffix(".tmp")
                tmp.write_bytes(resp.content)
                os.replace(tmp, path)
                return resp.content
            if resp.status_code == 404:
                raise SECNotFound(f"404 Not Found: {url}")
            if resp.status_code in RETRY_STATUS:
                retry_after = resp.headers.get("Retry-After")
                try:
                    wait = max(float(retry_after), backoff) if retry_after else backoff
                except ValueError:
                    wait = backoff
                if resp.status_code == 403:
                    # SEC answers 403 when the rate threshold is exceeded
                    # or the User-Agent is not acceptable.
                    wait = max(wait, 10)
                log.warning("HTTP %s on %s; retry in %ss", resp.status_code, url, wait)
                last_err = SECRequestError(f"HTTP {resp.status_code}: {url}")
                time.sleep(wait)
                continue
            raise SECRequestError(f"HTTP {resp.status_code}: {url}")
        raise SECRequestError(f"Giving up on {url}: {last_err}")

    def get_text(self, url: str) -> str:
        raw = self.get_bytes(url)
        for enc in ("utf-8", "cp1252", "latin-1"):
            try:
                return raw.decode(enc)
            except UnicodeDecodeError:
                continue
        return raw.decode("utf-8", errors="replace")

    def get_json(self, url: str) -> dict:
        return json.loads(self.get_bytes(url))
