"""Mistral AI provider tests: chat completions, structured output, reasoning
content blocks, error mapping, key checker, model suggestion, factory wiring,
and Alembic migration 0017. All offline (httpx.MockTransport)."""
import asyncio
import json

import httpx
import pytest
import sqlalchemy as sa
from pydantic import BaseModel

from lore.central import db as central
from lore.central import keys as K
from lore.central.models import ApiKey
from lore.config import LoreConfig
from lore.inference import key_scope
from lore.inference.gemini import GeminiAuthError, GeminiQuotaError, GeminiTransportError
from lore.inference.key_scope import KeyScope
from lore.inference.providers import factory, roles
from lore.inference.providers.base import (
    MISTRAL,
    ProviderKeyError,
    ProviderOutputError,
    ProviderQuotaError,
    ProviderRefusal,
    ProviderTransportError,
    ProviderUnavailableError,
)
from lore.inference.providers.mistral_model import MistralTextModel, _NO_JSON_SCHEMA
from lore.inference.providers.schema import strict_schema
from tests.central_fixtures import central_sessions

KEY = "MistralFakeKey1234567890abcdef12"


class Reply(BaseModel):
    answer: str
    note: str | None = None


def run(coro):
    return asyncio.run(coro)


def _transport(replies: list):
    seen: list[tuple[httpx.Request, dict]] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append((request, json.loads(request.content.decode()) if request.content else {}))
        nxt = replies.pop(0)
        if isinstance(nxt, BaseException):
            raise nxt
        return nxt

    return httpx.MockTransport(handle), seen


def _chat(content, *, finish_reason: str = "stop", tokens=(12, 5)) -> httpx.Response:
    return httpx.Response(200, json={
        "choices": [{"message": {"role": "assistant", "content": content},
                     "finish_reason": finish_reason}],
        "usage": {"prompt_tokens": tokens[0], "completion_tokens": tokens[1]},
    })


def test_json_schema_request_and_round_trip():
    _NO_JSON_SCHEMA.discard("mistral-small-latest")
    transport, seen = _transport([_chat('{"answer": "Valjean", "note": null}')])
    model = MistralTextModel(KEY, model="mistral-small-latest", transport=transport)
    out = run(model.generate_json("Qui est-ce ?", Reply))
    assert out == Reply(answer="Valjean")
    req, body = seen[0]
    assert req.headers["authorization"] == f"Bearer {KEY}"
    assert body["model"] == "mistral-small-latest"
    assert body["response_format"] == {
        "type": "json_schema",
        "json_schema": {"name": "Reply", "schema": strict_schema(Reply), "strict": True},
    }
    assert model.last_model == "mistral-small-latest"
    assert (model.input_tokens, model.output_tokens) == (12, 5)


def test_plain_text_and_magistral_chunked_content():
    chunks = [
        {"type": "thinking", "thinking": [{"type": "text", "text": "internal"}]},
        {"type": "text", "text": "Jean Valjean"},
    ]
    transport, seen = _transport([_chat(chunks)])
    model = MistralTextModel(KEY, model="magistral-medium-latest", transport=transport)
    assert run(model.generate("Who?")) == "Jean Valjean"
    assert "response_format" not in seen[0][1]


def test_json_schema_refusal_falls_back_to_json_object():
    name = "mistral-fallback-test"
    _NO_JSON_SCHEMA.discard(name)
    transport, seen = _transport([
        httpx.Response(400, json={"message": "response_format json_schema not supported"}),
        _chat('{"answer": "ok", "note": null}'),
    ])
    model = MistralTextModel(KEY, model=name, transport=transport)
    assert run(model.generate_json("q", Reply)) == Reply(answer="ok")
    assert seen[0][1]["response_format"]["type"] == "json_schema"
    assert seen[1][1]["response_format"] == {"type": "json_object"}
    assert "JSON Schema" in seen[1][1]["messages"][0]["content"]
    _NO_JSON_SCHEMA.discard(name)


def test_length_retries_once_and_content_filter_raises_refusal():
    transport, seen = _transport([
        _chat('{"answer": "cut', finish_reason="length"),
        _chat('{"answer": "done", "note": null}'),
    ])
    model = MistralTextModel(KEY, model="mistral-small-latest",
                             max_tokens=100, retry_max_tokens=200, transport=transport)
    assert run(model.generate_json("q", Reply)).answer == "done"
    assert [body["max_tokens"] for _, body in seen] == [100, 200]

    refuse_transport, _ = _transport([_chat("", finish_reason="content_filter")])
    with pytest.raises(ProviderRefusal):
        run(MistralTextModel(KEY, model="mistral-small-latest",
                             transport=refuse_transport).generate("q"))


@pytest.mark.parametrize("reply,lore_error,base", [
    (httpx.Response(401, json={"message": "Unauthorized"}), ProviderKeyError, GeminiAuthError),
    (httpx.Response(403, json={"message": "Forbidden"}), ProviderKeyError, GeminiAuthError),
    (httpx.Response(429, headers={"retry-after": "5"}, json={"message": "slow"}),
     ProviderQuotaError, GeminiQuotaError),
    (httpx.Response(503, json={"message": "overloaded"}),
     ProviderUnavailableError, GeminiQuotaError),
    (httpx.ConnectError("offline"), ProviderTransportError, GeminiTransportError),
])
def test_errors_map_and_never_leak_key(reply, lore_error, base):
    transport, _ = _transport([reply])
    model = MistralTextModel(KEY, model="mistral-small-latest", transport=transport)
    with pytest.raises(lore_error) as caught:
        run(model.generate("q"))
    assert isinstance(caught.value, base)
    assert KEY not in str(caught.value)
    assert KEY not in repr(model)


def test_scope_tracks_requests_usage_and_rejection():
    requests, usage = [], []
    scope = KeyScope("alice", KEY, on_request=requests.append, provider=MISTRAL,
                     on_usage=lambda *a: usage.append(a))
    transport, _ = _transport([
        _chat("ok", tokens=(40, 10)),
        httpx.Response(401, json={"message": "bad key"}),
    ])
    model = MistralTextModel(KEY, model="mistral-small-latest", transport=transport)
    with key_scope.bound(scope):
        assert run(model.generate("hi")) == "ok"
        with pytest.raises(ProviderKeyError):
            run(model.generate("hi"))
    assert scope.rejected
    assert requests == ["mistral-small-latest", "mistral-small-latest"]
    assert usage == [(MISTRAL, "mistral-small-latest", 40, 10)]


def test_mistral_chat_models_and_suggestion():
    ids = [
        "mistral-large-latest", "mistral-large-2411",
        "mistral-medium-latest", "mistral-small-latest", "mistral-small-2503",
        "ministral-8b-latest", "mistral-embed", "mistral-ocr-latest",
        "mistral-moderation-latest", "codestral-latest", "voxtral-mini-latest",
    ]
    chat = roles.mistral_chat_models(ids)
    assert "mistral-embed" not in chat
    assert "mistral-ocr-latest" not in chat
    assert "mistral-moderation-latest" not in chat
    assert "codestral-latest" not in chat
    assert "voxtral-mini-latest" not in chat
    assert "mistral-small-latest" in chat and "mistral-large-latest" in chat
    assert roles.suggest_mistral_model(ids) == "mistral-small-latest"
    assert roles.suggest_mistral_model(["mistral-large-2411", "mistral-large-latest"]) \
        == "mistral-large-latest"
    assert roles.suggest_mistral_model(["mistral-embed"]) is None


def test_mistral_key_checker_filters_capabilities_and_maps_status():
    def ok_handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == f"Bearer {KEY}"
        return httpx.Response(200, json={"data": [
            {"id": "mistral-small-latest", "capabilities": {"completion_chat": True}},
            {"id": "mistral-large-latest", "capabilities": {"completion_chat": True}},
            {"id": "mistral-embed", "capabilities": {"completion_chat": False}},
            {"id": "mistral-nochat", "capabilities": {"completion_chat": False}},
        ]})

    checker = K.MistralKeyChecker(transport=httpx.MockTransport(ok_handler))
    res = checker.check(KEY)
    assert res == K.CheckResult(K.CHECK_OK, ["mistral-large-latest", "mistral-small-latest"])

    bad = K.MistralKeyChecker(
        transport=httpx.MockTransport(lambda r: httpx.Response(401)))
    assert bad.check(KEY).status == K.CHECK_INVALID

    down = K.MistralKeyChecker(
        transport=httpx.MockTransport(lambda r: httpx.Response(503)))
    assert down.check(KEY).status == K.CHECK_UNAVAILABLE


def test_local_factory_and_central_key_service_round_trip(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("MISTRAL_API_KEY", KEY)
    monkeypatch.delenv("LORE_MULTI_USER", raising=False)
    cfg = LoreConfig(data_dir=tmp_path / "data",
                     llm={"provider": "mistral", "model": "mistral-small-latest"})
    creds = factory.credentials(cfg)
    assert (creds.provider, creds.key, creds.model) == (MISTRAL, KEY, "mistral-small-latest")
    built = factory.build(creds, cfg, "write", gemini_models=())
    assert isinstance(built, MistralTextModel) and built.model == "mistral-small-latest"

    with pytest.raises(ValueError, match="choose a Mistral model"):
        factory.build(factory.Credentials(MISTRAL, KEY), cfg, "write", gemini_models=())

    sessions, url = central_sessions(tmp_path, users=("alice",))
    ok_checker = K.MistralKeyChecker(transport=httpx.MockTransport(
        lambda r: httpx.Response(200, json={"data": [
            {"id": "mistral-small-latest", "capabilities": {"completion_chat": True}},
            {"id": "mistral-large-latest", "capabilities": {"completion_chat": True}},
        ]})))
    svc = K.KeyService(sessions, K.MasterKeys(bytes([2]) * 32),
                       checkers={MISTRAL: ok_checker})
    saved = svc.save("alice", KEY, MISTRAL)
    assert saved.stored and saved.models == ("mistral-large-latest", "mistral-small-latest")
    assert svc.active_provider("alice") == MISTRAL
    assert svc.credentials_for("alice").model == "mistral-small-latest"
    svc.choose("alice", MISTRAL, "mistral-large-latest", fast_model="mistral-small-latest")
    creds = svc.credentials_for("alice")
    assert (creds.model, creds.fast_model) == ("mistral-large-latest", "mistral-small-latest")

    # Migration 0017 downgrade cleanly drops mistral rows and re-upgrades cleanly.
    from alembic import command
    from lore.central.migrate import alembic_config
    command.downgrade(alembic_config(url), "0016")
    engine = central.make_engine(url)
    with engine.connect() as conn:
        assert conn.execute(sa.select(ApiKey.provider)).all() == []
    engine.dispose()
    central.upgrade(url)
