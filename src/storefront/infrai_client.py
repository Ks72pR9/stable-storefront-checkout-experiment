"""Small Infrai REST client shared by flag and user lookups."""

from __future__ import annotations

import os
import time
from typing import Any

import httpx

BASE_URL = "https://api.infrai.cc"


class InfraiError(Exception):
    def __init__(self, code: str, details: dict[str, Any], status_code: int) -> None:
        super().__init__(details.get("message") or code)
        self.code = code
        self.details = details
        self.status_code = status_code


class InfraiClient:
    def __init__(
        self,
        api_key: str | None = None,
        base_url: str = BASE_URL,
        transport: httpx.BaseTransport | None = None,
        max_attempts: int = 3,
    ) -> None:
        self.api_key = api_key or os.environ["INFRAI_API_KEY"]
        self.max_attempts = max_attempts
        self.http = httpx.Client(
            base_url=base_url,
            headers={"Authorization": f"Bearer {self.api_key}"},
            timeout=10.0,
            transport=transport,
        )

    def close(self) -> None:
        self.http.close()

    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        for attempt in range(self.max_attempts):
            try:
                response = self.http.request("GET", path, params=params)
            except httpx.RequestError:
                if attempt + 1 == self.max_attempts:
                    raise
                time.sleep(0.25 * (2**attempt))
                continue

            try:
                envelope = response.json()
            except ValueError as exc:
                response.raise_for_status()
                raise RuntimeError("Infrai returned a non-JSON response") from exc

            if response.status_code == 429 and attempt + 1 < self.max_attempts:
                retry_after = response.headers.get("Retry-After")
                delay = float(retry_after) if retry_after else 0.25 * (2**attempt)
                time.sleep(delay)
                continue

            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                raise InfraiError(
                    str(error.get("code") or "request rejected"),
                    error,
                    response.status_code,
                )
            if response.status_code >= 500:
                response.raise_for_status()
            return envelope.get("data")

        raise RuntimeError("Infrai request attempts exhausted")

    def get_user(self, user_id: str) -> dict[str, Any]:
        data = self._get(f"/v1/auth/user/get/{user_id}")
        return data if isinstance(data, dict) else {}

    def get_flag_value(self, key: str, default_value: str) -> Any:
        data = self._get(
            f"/v1/flags/get_value/{key}",
            params={"default": default_value},
        )
        return data["value"]
