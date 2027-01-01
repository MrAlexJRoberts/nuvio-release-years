from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

RETRY_STATUSES = {429, 500, 502, 503, 504}


class WebError(Exception):
    pass


def request_bytes(url: str, *, headers: dict[str, str] | None = None, body: Any = None, attempts: int = 3) -> bytes:
    """GET, or POST when a body is given. Errors name the host only, as the query string can hold an API key."""
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, headers={"User-Agent": "nuvio-release-years", **(headers or {})})
    if data is not None:
        request.add_header("Content-Type", "application/json")
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code not in RETRY_STATUSES or attempt == attempts:
                raise WebError(f"{request.host} returned HTTP {error.code}") from None
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            if attempt == attempts:
                raise WebError(f"{request.host} could not be reached: {getattr(error, 'reason', error)}") from None
        time.sleep(2**attempt)
    raise AssertionError("unreachable")


def request_json(url: str, *, headers: dict[str, str] | None = None, body: Any = None) -> Any:
    content = request_bytes(url, headers={"Accept": "application/json", **(headers or {})}, body=body)
    try:
        return json.loads(content) if content else None
    except json.JSONDecodeError:
        raise WebError(f"{urllib.parse.urlsplit(url).hostname} did not return JSON") from None
