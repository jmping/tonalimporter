"""Client for the optional, host-owned ToneGet update service."""
from __future__ import annotations

import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class CompanionUpdateError(Exception):
    """The optional companion updater is not reachable or refused the request."""


class CompanionUpdater:
    def __init__(self, url: str, key: str) -> None:
        self.url = url.rstrip("/")
        self.key = key

    def _request(self, path: str, method: str = "GET") -> dict[str, Any]:
        req = Request(
            f"{self.url}{path}",
            method=method,
            headers={
                "Authorization": f"Bearer {self.key}",
                "Accept": "application/json",
            },
        )
        try:
            with urlopen(req, timeout=15) as response:  # noqa: S310 - explicitly configured local updater
                return json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, ValueError, OSError) as exc:
            raise CompanionUpdateError("Unable to communicate with local companion updater") from exc

    def status(self) -> dict[str, Any]:
        return self._request("/status")

    def update(self) -> dict[str, Any]:
        return self._request("/update", "POST")
