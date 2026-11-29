"""Mistral AI over its Chat Completions API (`https://api.mistral.ai/v1`).

Uses plain `httpx.AsyncClient` against Mistral's standard `/chat/completions`
endpoint so no extra SDK dependency is required:

- Structured output: `response_format = {"type": "json_schema", "json_schema":
  {"name": ..., "schema": ..., "strict": True}}` with the same strict schema
  Claude and OpenAI receive (`providers/schema.py`). If a model rejects
  `json_schema` (HTTP 400/422 mentioning schema/response_format), falls back
  to `{"type": "json_object"}` with the schema appended to the prompt, and
  validates every reply against pydantic (with one corrective retry on invalid
  JSON/schema).
- Reasoning models (e.g. `magistral-*`) may return `message.content` as a list
  of typed chunks (`thinking`, `text`); only `text` chunks are joined.
- `finish_reason == "length"` is retried once with a higher `max_tokens` cap;
  `content_filter` / safety refusals raise `ProviderRefusal`.
- Errors map onto LORE's provider error hierarchy (`ProviderKeyError`,
  `ProviderQuotaError`, `ProviderUnavailableError`, `ProviderTransportError`,
  `ProviderOutputError`). The API key never appears in reprs or error messages.
"""
from __future__ import annotations

import json
import time
from collections.abc import Callable
from typing import Any

import httpx
from pydantic import ValidationError

from lore.inference.providers.base import (
    MISTRAL,
    Model,
    ProviderError,
    ProviderKeyError,
    ProviderOutputError,
    ProviderQuotaError,
    ProviderRefusal,
    ProviderTransportError,
    ProviderUnavailableError,
)
from lore.inference.providers.openai_compatible import (
    JSON_INSTRUCTION,
    RETRY_INSTRUCTION,
    _clean,
    _format_name,
    _refuses_json_schema,
    _retry_after,
    _server_says,
    _short_error,
)
from lore.inference.providers.schema import decode, strict_schema

BASE_URL = "https://api.mistral.ai/v1"
MAX_TOKENS = 16000
RETRY_MAX_TOKENS = 32000
TIMEOUT_S = 600.0

Usage = Callable[[str, str, int, int], None]

# Models that refused `json_schema` response_format during this process.
_NO_JSON_SCHEMA: set[str] = set()


class _SchemaRefused(Exception):
    """Mistral answered 400/422 to a json_schema response_format."""


def _extract_content(message: Any) -> str:
    """Extract plain text from a Mistral choice message.

    Standard models return a string; reasoning models (e.g. Magistral) may
    return a list of content chunks (`{"type": "thinking", ...}`,
    `{"type": "text", "text": "..."}`).
    """
    if not isinstance(message, dict):
        return ""
    content = message.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and item.get("type") == "text":
                text = item.get("text")
                if isinstance(text, str):
                    parts.append(text)
        return "".join(parts)
    return ""


class MistralTextModel:
    """One Mistral AI model behind LORE's TextModel surface."""

    provider = MISTRAL

    def __init__(self, api_key: str | None, *, model: str,
                 base_url: str = BASE_URL,
                 max_tokens: int = MAX_TOKENS,
                 retry_max_tokens: int = RETRY_MAX_TOKENS,
                 transport: httpx.AsyncBaseTransport | None = None,
                 timeout: float = TIMEOUT_S,
                 on_usage: Usage | None = None) -> None:
        if not model:
            raise ValueError("a Mistral model must be chosen (none is assumed)")
        self._base_url = base_url.rstrip("/")
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._client = httpx.AsyncClient(base_url=self._base_url, headers=headers,
                                         timeout=timeout, transport=transport)
        self.model = model
        self.models = (model,)
        self._max_tokens = max_tokens
        self._retry_max_tokens = retry_max_tokens
        self._on_usage = on_usage
        self.last_model: str | None = None
        self.requests_made = 0
        self.attempts: dict[str, int] = {}
        self.input_tokens = 0
        self.output_tokens = 0

    def __repr__(self) -> str:
        return f"MistralTextModel({self.model!r})"

    def _error(self, response: httpx.Response) -> BaseException:
        status = response.status_code
        if status in (401, 403):
            return ProviderKeyError(
                f"HTTP {status}: Mistral rejected the API key.", provider=MISTRAL)
        if status == 429:
            wait = _retry_after(response)
            hint = f" (retry after {wait:g}s)" if wait is not None else ""
            return ProviderQuotaError(
                f"HTTP 429 from {self.model}: rate limited{hint}.",
                provider=MISTRAL, retry_after=wait)
        if status >= 500:
            return ProviderUnavailableError(
                f"HTTP {status} from {self.model}: Mistral is overloaded or failing.",
                provider=MISTRAL)
        return ProviderError(
            f"HTTP {status} from {self.model}: {_server_says(response)}",
            provider=MISTRAL)

    async def _post(self, messages: list[dict], max_tokens: int,
                    response_format: dict | None) -> httpx.Response:
        body: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens,
            "stream": False,
        }
        if response_format is not None:
            body["response_format"] = response_format
        self.requests_made += 1
        self.attempts[self.model] = self.attempts.get(self.model, 0) + 1
        key_scope.note_request(self.model)
        started = time.monotonic()
        try:
            response = await self._client.post("/chat/completions", json=body)
        except httpx.HTTPError as exc:
            error = ProviderTransportError(
                f"could not reach the Mistral API ({type(exc).__name__}).",
                provider=MISTRAL)
            tracing.note_attempt(self.model, ok=False,
                                 latency_s=time.monotonic() - started, error=error)
            raise error from None
        ok = response.status_code < 400
        tracing.note_attempt(self.model, ok=ok, latency_s=time.monotonic() - started,
                             error=None if ok else self._error(response))
        return response

    async def _chat(self, messages: list[dict], response_format: dict | None) -> str:
        caps = (self._max_tokens, self._retry_max_tokens)
        for attempt, cap in enumerate(caps):
            response = await self._post(messages, cap, response_format)
            if (response_format is not None
                    and response_format.get("type") == "json_schema"
                    and _refuses_json_schema(response)):
                _NO_JSON_SCHEMA.add(self.model)
                raise _SchemaRefused()
            if response.status_code >= 400:
                error = self._error(response)
                if isinstance(error, ProviderKeyError):
                    key_scope.note_rejection()
                raise error
            try:
                payload = response.json()
                choice = payload["choices"][0]
                message = choice["message"]
                text = _extract_content(message)
            except (ValueError, KeyError, IndexError, TypeError, AttributeError):
                self.last_model = self.model
                raise ProviderOutputError(
                    f"{self.model} sent a reply that is not a chat completion",
                    response.text[:2000], self.model, provider=MISTRAL) from None
            usage = payload.get("usage") if isinstance(payload, dict) else None
            if isinstance(usage, dict):
                tokens_in = int(usage.get("prompt_tokens") or 0)
                tokens_out = int(usage.get("completion_tokens") or 0)
                self.input_tokens += tokens_in
                self.output_tokens += tokens_out
                key_scope.note_usage(MISTRAL, self.model, tokens_in, tokens_out)
                if self._on_usage is not None:
                    self._on_usage(MISTRAL, self.model, tokens_in, tokens_out)
            reason = choice.get("finish_reason")
            if reason in ("content_filter", "refusal"):
                self.last_model = self.model
                raise ProviderRefusal(
                    f"{self.model} declined this request.",
                    provider=MISTRAL, model=self.model, category=reason)
            if reason in ("length", "model_length"):
                if attempt + 1 < len(caps):
                    continue
                self.last_model = self.model
                raise ProviderOutputError(
                    f"{self.model} ran out of output tokens ({cap}) before finishing.",
                    text, self.model, provider=MISTRAL)
            self.last_model = self.model
            if not _clean(text):
                raise ProviderOutputError(
                    f"{self.model} returned an empty answer",
                    text, self.model, provider=MISTRAL)
            return text
        raise AssertionError("unreachable")

    async def generate(self, prompt: str, *, exhausted_hint: str | None = None) -> str:
        return _clean(await self._chat([{"role": "user", "content": prompt}], None))

    async def generate_json(self, prompt: str, schema: type[Model], *,
                            exhausted_hint: str | None = None,
                            avoid: str | None = None) -> Model:
        strict = strict_schema(schema)
        schema_text = json.dumps(strict)
        messages = [{"role": "user", "content": prompt}]
        fmt: dict | None = None
        if self.model not in _NO_JSON_SCHEMA:
            fmt = {
                "type": "json_schema",
                "json_schema": {
                    "name": _format_name(schema.__name__),
                    "schema": strict,
                    "strict": True,
                },
            }
            try:
                text = await self._chat(messages, fmt)
            except _SchemaRefused:
                fmt = None
        if fmt is None:
            messages = [{"role": "user",
                         "content": prompt + JSON_INSTRUCTION.format(schema=schema_text)}]
            fmt = {"type": "json_object"}
            text = await self._chat(messages, fmt)
        try:
            return decode(_clean(text), schema)
        except (ValidationError, json.JSONDecodeError) as exc:
            error = _short_error(exc)
        retry = [*messages, {"role": "assistant", "content": text},
                 {"role": "user", "content": RETRY_INSTRUCTION.format(
                     error=error, schema=schema_text)}]
        text = await self._chat(retry, fmt)
        try:
            return decode(_clean(text), schema)
        except (ValidationError, json.JSONDecodeError) as exc:
            raise ProviderOutputError(
                f"{self.model} returned output that is not a valid {schema.__name__}"
                f" JSON object, twice ({_short_error(exc)}). Raw start: {text[:200]!r}",
                text, self.model, provider=MISTRAL) from exc

    async def aclose(self) -> None:
        await self._client.aclose()


from lore import tracing  # noqa: E402
from lore.inference import key_scope  # noqa: E402
