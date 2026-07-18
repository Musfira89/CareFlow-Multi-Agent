"""Shared LLM helper — one place where every agent talks to the model.

JSON mode guarantees parseable output; retry-with-backoff survives free-tier
rate limits. Keeping this in ONE module means every agent gets the same
reliability for free.
"""

from __future__ import annotations

import asyncio
import functools
import json
import random
from collections.abc import Callable

from groq import AsyncGroq

from .config import get_settings

_client: AsyncGroq | None = None


def _get_client() -> AsyncGroq:
    global _client
    if _client is None:
        settings = get_settings()
        if not settings.groq_api_key:
            raise RuntimeError(
                "GROQ_API_KEY is not set. Copy .env.example to .env and add your key."
            )
        _client = AsyncGroq(api_key=settings.groq_api_key)
    return _client


def async_retry(max_attempts: int = 3, base_delay: float = 2.0) -> Callable:
    """Retry an async function with exponential backoff + jitter."""

    def decorator(fn: Callable) -> Callable:
        @functools.wraps(fn)
        async def wrapper(*args, **kwargs):
            last_error: Exception | None = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return await fn(*args, **kwargs)
                except Exception as exc:  # noqa: BLE001
                    last_error = exc
                    if attempt == max_attempts:
                        break
                    await asyncio.sleep(base_delay * (2 ** (attempt - 1)) + random.uniform(0, 0.5))
            raise last_error  # type: ignore[misc]

        return wrapper

    return decorator


@async_retry()
async def call_llm_json(prompt: str, temperature: float = 0.1) -> dict:
    """One JSON-mode LLM call. Returns the parsed dict."""
    settings = get_settings()
    response = await _get_client().chat.completions.create(
        model=settings.groq_model,
        messages=[{"role": "user", "content": prompt}],
        temperature=temperature,
        response_format={"type": "json_object"},
    )
    return json.loads(response.choices[0].message.content or "{}")
