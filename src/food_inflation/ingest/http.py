"""Shared HTTP client settings for the download scripts."""

from __future__ import annotations

import httpx

from food_inflation.config import HTTP_USER_AGENT


def make_client(timeout_seconds: float = 60.0) -> httpx.Client:
    return httpx.Client(
        headers={"User-Agent": HTTP_USER_AGENT},
        timeout=timeout_seconds,
        follow_redirects=True,
    )
