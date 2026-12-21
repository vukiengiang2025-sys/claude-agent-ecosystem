"""Small, dependency-light HTTP client with bounded retry and rate-limit handling."""
from __future__ import annotations

import json
import os
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any


class APIError(RuntimeError):
    """Raised when an external API request cannot be completed."""


class PublicAPI:
    def __init__(self, token: str | None = None, attempts: int = 4) -> None:
        self.token = token or os.getenv("GITHUB_TOKEN")
        self.attempts = attempts

    def get_json(self, url: str, *, accept: str = "application/vnd.github+json") -> Any:
        headers = {
            "Accept": accept,
            "User-Agent": "claude-agent-ecosystem/0.1 (+https://github.com)",
        }
        if self.token and "api.github.com" in url:
            headers["Authorization"] = f"Bearer {self.token}"
        request = urllib.request.Request(url, headers=headers)
        last_error: Exception | None = None
        for attempt in range(self.attempts):
            try:
                with urllib.request.urlopen(request, timeout=25) as response:  # nosec B310
                    return json.loads(response.read().decode("utf-8"))
            except urllib.error.HTTPError as error:
                last_error = error
                retryable = error.code in {408, 425, 429, 500, 502, 503, 504}
                if error.code == 403 and (
                    error.headers.get("X-RateLimit-Remaining") == "0"
                    or "rate limit" in error.read().decode("utf-8", "ignore").lower()
                ):
                    retryable = True
                if not retryable or attempt + 1 == self.attempts:
                    raise APIError(f"GET {url} failed with HTTP {error.code}") from error
                delay = self._retry_delay(error, attempt)
            except (OSError, json.JSONDecodeError) as error:
                # URLError, TimeoutError and http.client.RemoteDisconnected are all OSError.
                last_error = error
                if attempt + 1 == self.attempts:
                    break
                delay = min(30, 2**attempt) + secrets.SystemRandom().random()
            time.sleep(delay)
        raise APIError(f"GET {url} failed after retries: {last_error}") from last_error

    def post_json(self, url: str, payload: dict[str, Any], *, accept: str = "application/json") -> Any:
        body = json.dumps(payload).encode("utf-8")
        headers = {
            "Accept": accept,
            "Content-Type": "application/json",
            "User-Agent": "claude-agent-ecosystem/0.1",
        }
        if self.token and "api.github.com" in url:
            headers["Authorization"] = f"Bearer {self.token}"
        request = urllib.request.Request(url, data=body, headers=headers, method="POST")
        last_error: Exception | None = None
        for attempt in range(self.attempts):
            try:
                with urllib.request.urlopen(request, timeout=25) as response:  # nosec B310
                    return json.loads(response.read().decode("utf-8"))
            except urllib.error.HTTPError as error:
                last_error = error
                if error.code not in {408, 425, 429, 500, 502, 503, 504} or attempt + 1 == self.attempts:
                    raise APIError(f"POST {url} failed with HTTP {error.code}") from error
                delay = self._retry_delay(error, attempt)
            except (OSError, json.JSONDecodeError) as error:
                # URLError, TimeoutError and http.client.RemoteDisconnected are all OSError.
                last_error = error
                if attempt + 1 == self.attempts:
                    break
                delay = min(30, 2**attempt) + secrets.SystemRandom().random()
            time.sleep(delay)
        raise APIError(f"POST {url} failed after retries: {last_error}") from last_error

    @staticmethod
    def _retry_delay(error: urllib.error.HTTPError, attempt: int) -> float:
        retry_after = error.headers.get("Retry-After")
        if retry_after:
            try:
                return min(300, max(0, float(retry_after)))
            except ValueError:
                try:
                    retry_at = parsedate_to_datetime(retry_after)
                    return min(300, max(0, (retry_at - datetime.now(timezone.utc)).total_seconds()))
                except (TypeError, ValueError):
                    pass
        reset = error.headers.get("X-RateLimit-Reset")
        remaining = error.headers.get("X-RateLimit-Remaining")
        if reset and remaining == "0":
            try:
                return min(300, max(0, float(reset) - time.time()))
            except ValueError:
                pass
        return min(30, 2**attempt) + secrets.SystemRandom().random()


def api_url(path: str, params: dict[str, str] | None = None) -> str:
    url = f"https://api.github.com/{path.lstrip('/')}"
    return f"{url}?{urllib.parse.urlencode(params)}" if params else url

