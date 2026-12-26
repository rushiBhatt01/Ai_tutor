"""Offline contract tests for the opt-in plain-text Groq fallback."""
import json
import os
import sys
import types
from types import SimpleNamespace
from unittest.mock import patch

import httpx
import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from functions.script import llm_providers as providers


MESSAGES = [SystemMessage(content="system marker"), HumanMessage(content="question marker")]


@pytest.fixture(autouse=True)
def provider_keys(monkeypatch):
    monkeypatch.setenv("GROQ_FALLBACK_ENABLED", "true")
    monkeypatch.setenv("GROQ_API_KEY", "groq-key-marker")
    monkeypatch.setattr(providers, "_resolve_cerebras_key", lambda: "cerebras-key-marker")
    monkeypatch.setattr(providers, "_resolve_gemini_key", lambda: "gemini-key-marker")
    monkeypatch.setattr(providers.time, "sleep", lambda _seconds: None)


def _status_error(status):
    response = httpx.Response(status, request=httpx.Request("POST", "https://provider.invalid"))
    try:
        response.raise_for_status()
    except httpx.HTTPStatusError as error:
        return error
    raise AssertionError("expected HTTPStatusError")


@pytest.mark.parametrize("status", [429, 500, 502, 503, 504])
def test_eligible_status_uses_existing_groq_slot(status):
    seen = []

    def factory(provider, **_kwargs):
        seen.append(provider)
        if provider == "cerebras":
            return SimpleNamespace(invoke=lambda _messages: (_ for _ in ()).throw(_status_error(status)))
        return SimpleNamespace(invoke=lambda _messages: SimpleNamespace(content=" groq result "))

    with patch.object(providers, "get_chat_model", side_effect=factory):
        assert providers.invoke_with_fallback(MESSAGES) == "groq result"
    assert seen == ["cerebras", "groq"]


def test_501_and_permanent_errors_do_not_use_groq():
    for error in (_status_error(501), _status_error(401), _status_error(403), ValueError("bad schema")):
        seen = []

        def factory(provider, **_kwargs):
            seen.append(provider)
            if provider == "gemini":
                return SimpleNamespace(invoke=lambda _messages: SimpleNamespace(content="recovered"))
            return SimpleNamespace(invoke=lambda _messages: (_ for _ in ()).throw(error))

        with patch.object(providers, "get_chat_model", side_effect=factory):
            assert providers.invoke_with_fallback(MESSAGES) == "recovered"
        assert seen == ["cerebras", "cerebras", "gemini"]


@pytest.mark.parametrize("error", [TimeoutError("offline"), ConnectionError("offline"),
                                    httpx.ConnectError("offline", request=httpx.Request("GET", "https://x")),
                                    httpx.ReadTimeout("offline", request=httpx.Request("GET", "https://x"))])
def test_connection_timeout_and_wrapped_causes_are_eligible(error):
    seen = []

    def factory(provider, **_kwargs):
        seen.append(provider)
        if provider == "cerebras":
            return SimpleNamespace(invoke=lambda _messages: (_ for _ in ()).throw(error))
        return SimpleNamespace(invoke=lambda _messages: SimpleNamespace(content="ok"))

    with patch.object(providers, "get_chat_model", side_effect=factory):
        assert providers.invoke_with_fallback(MESSAGES) == "ok"
    assert seen == ["cerebras", "groq"]

    wrapped = RuntimeError("opaque")
    wrapped.__cause__ = RuntimeError("still opaque")
    wrapped.__cause__.__cause__ = TimeoutError("offline")
    assert providers._availability_failure(wrapped)
    too_deep = RuntimeError("opaque")
    cursor = too_deep
    for _ in range(4):
        child = RuntimeError("opaque")
        cursor.__cause__ = child
        cursor = child
    cursor.__cause__ = TimeoutError("offline")
    assert not providers._availability_failure(too_deep)


@pytest.mark.parametrize("flag,key", [(None, "groq-key-marker"), ("false", "groq-key-marker"),
                                       ("true", " ")])
def test_flag_off_or_blank_groq_key_preserves_legacy_sequence(monkeypatch, flag, key):
    if flag is None:
        monkeypatch.delenv("GROQ_FALLBACK_ENABLED")
    else:
        monkeypatch.setenv("GROQ_FALLBACK_ENABLED", flag)
    monkeypatch.setenv("GROQ_API_KEY", key)
    seen = []

    def factory(provider, **_kwargs):
        seen.append(provider)
        if provider == "gemini":
            return SimpleNamespace(invoke=lambda _messages: SimpleNamespace(content="gemini"))
        return SimpleNamespace(invoke=lambda _messages: (_ for _ in ()).throw(TimeoutError()))

    with patch.object(providers, "get_chat_model", side_effect=factory):
        assert providers.invoke_with_fallback(MESSAGES) == "gemini"
    assert seen == ["cerebras", "cerebras", "gemini"]


def test_disabled_legacy_arguments_and_output_stripping_are_unchanged(monkeypatch):
    monkeypatch.setenv("GROQ_FALLBACK_ENABLED", "false")
    with patch.object(providers, "get_chat_model", return_value=SimpleNamespace(
            invoke=lambda _messages: SimpleNamespace(content="  legacy response  "))) as factory:
        assert providers.invoke_with_fallback(MESSAGES) == "legacy response"
    factory.assert_called_once_with(provider="cerebras", temperature=0.3, max_tokens=4000,
                                    json_mode=False, response_format=None, reasoning_effort=None)


@pytest.mark.parametrize("kwargs", [{"json_mode": True}, {"response_format": {"type": "json_schema"}}])
def test_json_and_structured_calls_never_select_groq(kwargs):
    seen = []

    def factory(provider, **_kwargs):
        seen.append(provider)
        if provider == "gemini":
            return SimpleNamespace(invoke=lambda _messages: SimpleNamespace(content="json"))
        return SimpleNamespace(invoke=lambda _messages: (_ for _ in ()).throw(TimeoutError()))

    with patch.object(providers, "get_chat_model", side_effect=factory):
        assert providers.invoke_with_fallback(MESSAGES, **kwargs) == "json"
    expected = ["cerebras", "gemini"] if kwargs.get("response_format") else ["cerebras", "cerebras", "gemini"]
    assert seen == expected


def test_groq_model_rejects_structured_requests_directly():
    for kwargs in ({"json_mode": True}, {"response_format": {"type": "json_schema"}}):
        with pytest.raises(ValueError, match="bounded plain-text"):
            providers.get_chat_model(provider="groq", timeout=1, **kwargs)


def test_groq_failure_constructor_failure_empty_and_gemini_recovery(monkeypatch):
    seen = []

    def factory(provider, **_kwargs):
        seen.append(provider)
        if provider == "cerebras":
            return SimpleNamespace(invoke=lambda _messages: (_ for _ in ()).throw(TimeoutError()))
        if provider == "groq":
            raise RuntimeError("constructor marker")
        return SimpleNamespace(invoke=lambda _messages: SimpleNamespace(content="recovered"))

    with patch.object(providers, "get_chat_model", side_effect=factory):
        assert providers.invoke_with_fallback(MESSAGES) == "recovered"
    assert seen == ["cerebras", "groq", "gemini"]

    seen.clear()

    def empty_factory(provider, **_kwargs):
        seen.append(provider)
        if provider == "cerebras":
            return SimpleNamespace(invoke=lambda _messages: (_ for _ in ()).throw(TimeoutError()))
        if provider == "groq":
            return SimpleNamespace(invoke=lambda _messages: SimpleNamespace(content="  "))
        return SimpleNamespace(invoke=lambda _messages: SimpleNamespace(content="gemini"))

    with patch.object(providers, "get_chat_model", side_effect=empty_factory):
        assert providers.invoke_with_fallback(MESSAGES) == "gemini"
    assert seen == ["cerebras", "groq", "gemini"]


def test_missing_cerebras_gemini_and_all_keys_keep_existing_contract(monkeypatch):
    monkeypatch.setattr(providers, "_resolve_cerebras_key", lambda: None)
    monkeypatch.setattr(providers, "_resolve_gemini_key", lambda: None)
    with patch.object(providers, "get_chat_model") as factory:
        with pytest.raises(ValueError, match="No LLM API keys found"):
            providers.invoke_with_fallback(MESSAGES)
        factory.assert_not_called()

    monkeypatch.setattr(providers, "_resolve_cerebras_key", lambda: None)
    monkeypatch.setattr(providers, "_resolve_gemini_key", lambda: "gemini-key-marker")
    with patch.object(providers, "get_chat_model", return_value=SimpleNamespace(
            invoke=lambda _messages: SimpleNamespace(content="only Gemini"))) as factory:
        assert providers.invoke_with_fallback(MESSAGES) == "only Gemini"
    assert [c.kwargs["provider"] for c in factory.call_args_list] == ["gemini"]


def test_missing_gemini_key_and_all_provider_failures_preserve_value_error(monkeypatch):
    monkeypatch.setattr(providers, "_resolve_gemini_key", lambda: None)
    seen = []

    def failed_factory(provider, **_kwargs):
        seen.append(provider)
        return SimpleNamespace(invoke=lambda _messages: (_ for _ in ()).throw(TimeoutError()))

    with patch.object(providers, "get_chat_model", side_effect=failed_factory):
        with pytest.raises(ValueError, match="^All LLM providers failed\\. Last error: TimeoutError$"):
            providers.invoke_with_fallback(MESSAGES)
    assert seen == ["cerebras", "groq"]


def test_cerebras_groq_and_gemini_failure_keeps_final_value_error_contract():
    seen = []

    def factory(provider, **_kwargs):
        seen.append(provider)
        if provider == "cerebras":
            error = TimeoutError("offline")
        else:
            error = RuntimeError("provider failed")
        return SimpleNamespace(invoke=lambda _messages: (_ for _ in ()).throw(error))

    with patch.object(providers, "get_chat_model", side_effect=factory):
        with pytest.raises(ValueError, match="^All LLM providers failed\\. Last error: RuntimeError$"):
            providers.invoke_with_fallback(MESSAGES)
    assert seen == ["cerebras", "groq", "gemini"]


def test_empty_cerebras_is_not_availability_and_does_not_select_groq():
    seen = []

    def factory(provider, **_kwargs):
        seen.append(provider)
        if provider == "gemini":
            return SimpleNamespace(invoke=lambda _messages: SimpleNamespace(content="recovered"))
        return SimpleNamespace(invoke=lambda _messages: SimpleNamespace(content=""))

    with patch.object(providers, "get_chat_model", side_effect=factory):
        assert providers.invoke_with_fallback(MESSAGES) == "recovered"
    assert seen == ["cerebras", "cerebras", "gemini"]


@pytest.mark.parametrize("advance,expected", [(0, ["cerebras", "groq", "gemini"]),
                                                (120, ["cerebras", "gemini"]),
                                                (180, ["cerebras"])])
def test_deadline_reserves_gemini_and_skips_exhausted_slots(monkeypatch, advance, expected):
    clock = [0.0]
    monkeypatch.setattr(providers, "time", SimpleNamespace(monotonic=lambda: clock[0], sleep=lambda _: None))
    seen = []

    def factory(provider, **kwargs):
        seen.append((provider, kwargs.get("timeout")))

        def invoke(_messages):
            if provider == "cerebras":
                clock[0] = advance
                raise TimeoutError()
            if provider == "groq":
                raise TimeoutError()
            return SimpleNamespace(content="gemini")
        return SimpleNamespace(invoke=invoke)

    with patch.object(providers, "get_chat_model", side_effect=factory):
        if advance == 180:
            with pytest.raises(ValueError, match="All LLM providers failed"):
                providers.invoke_with_fallback(MESSAGES)
        else:
            assert providers.invoke_with_fallback(MESSAGES) == "gemini"
    assert [provider for provider, _ in seen] == expected
    if advance == 0:
        assert seen == [("cerebras", 60.0), ("groq", 60.0), ("gemini", 60.0)]
    if advance == 120:
        assert seen == [("cerebras", 60.0), ("gemini", 60.0)]


def test_deadline_without_gemini_allows_only_two_60_second_slots(monkeypatch):
    monkeypatch.setattr(providers, "_resolve_gemini_key", lambda: None)
    clock = [0.0]
    monkeypatch.setattr(providers, "time", SimpleNamespace(monotonic=lambda: clock[0], sleep=lambda _: None))
    slots = []

    def factory(provider, **kwargs):
        slots.append((provider, kwargs.get("timeout")))
        return SimpleNamespace(invoke=lambda _messages: (_ for _ in ()).throw(TimeoutError()))

    with patch.object(providers, "get_chat_model", side_effect=factory):
        with pytest.raises(ValueError, match="All LLM providers failed"):
            providers.invoke_with_fallback(MESSAGES)
    assert slots == [("cerebras", 60.0), ("groq", 60.0)]


def test_initialization_is_charged_against_each_slot(monkeypatch):
    clock = [0.0]
    monkeypatch.setattr(providers, "time", SimpleNamespace(monotonic=lambda: clock[0], sleep=lambda _: None))
    seen = []
    bound = []

    def factory(provider, **kwargs):
        clock[0] += 5
        seen.append((provider, kwargs["timeout"], clock[0]))
        def bind(timeout):
            bound.append(timeout)
            if provider == "cerebras":
                return SimpleNamespace(invoke=lambda _messages: (_ for _ in ()).throw(TimeoutError()))
            return SimpleNamespace(invoke=lambda _messages: SimpleNamespace(content="ok"))
        return SimpleNamespace(bind=bind)

    with patch.object(providers, "get_chat_model", side_effect=factory):
        assert providers.invoke_with_fallback(MESSAGES) == "ok"
    assert seen[0] == ("cerebras", 60.0, 5.0)
    assert seen[1] == ("groq", 60.0, 10.0)
    assert bound == [55, 55]


def _chat_completion(request):
    return httpx.Response(200, json={
        "id": "offline", "object": "chat.completion", "created": 1,
        "model": "openai/gpt-oss-120b",
        "choices": [{"index": 0, "message": {"role": "assistant", "content": "transport-ok"},
                     "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 2, "completion_tokens": 1, "total_tokens": 3},
    }, request=request)


@pytest.mark.parametrize("route", ["chatcerebras", "chatopenai", "groq_direct"])
def test_installed_openai_compatible_adapters_capture_exact_single_request(monkeypatch, route):
    captured = []

    def send(_self, request):
        captured.append(request)
        return _chat_completion(request)

    with patch.object(httpx.HTTPTransport, "handle_request", send):
        if route == "chatopenai":
            # Force only the first adapter constructor to fail, then use the installed ChatOpenAI.
            broken = types.ModuleType("langchain_cerebras")
            broken.ChatCerebras = lambda **_kwargs: (_ for _ in ()).throw(RuntimeError("unavailable"))
            with patch.dict(sys.modules, {"langchain_cerebras": broken}):
                model = providers.get_chat_model(provider="cerebras", timeout=2, reasoning_effort="low")
        elif route == "chatcerebras":
            model = providers.get_chat_model(provider="cerebras", timeout=2, reasoning_effort="low")
        else:
            model = providers.get_chat_model(provider="groq", timeout=2, reasoning_effort="low")
        result = model.invoke(MESSAGES)

    assert isinstance(result, AIMessage)
    assert result.content == "transport-ok"
    assert len(captured) == 1
    request = captured[0]
    body = json.loads(request.content)
    expected_host = "api.groq.com" if route == "groq_direct" else "api.cerebras.ai"
    expected_key = "groq-key-marker" if route == "groq_direct" else "cerebras-key-marker"
    assert request.url.host == expected_host
    assert request.headers["authorization"] == f"Bearer {expected_key}"
    assert body["messages"] == [{"role": "system", "content": "system marker"},
                                {"role": "user", "content": "question marker"}]
    assert body["temperature"] == 0.3
    assert body.get("max_tokens", body.get("max_completion_tokens")) == 4000
    assert body.get("reasoning_effort") == "low"
    expected_model = "openai/gpt-oss-120b" if route == "groq_direct" else "gpt-oss-120b"
    assert body["model"] == expected_model
    if route == "groq_direct":
        assert "response_format" not in body


def test_gemini_uses_only_gemini_credential_and_single_call(monkeypatch):
    captured = []

    def send(_self, request):
        captured.append(request)
        body = {"candidates": [{"content": {"parts": [{"text": "gemini-ok"}], "role": "model"},
                                "finishReason": "STOP"}]}
        return httpx.Response(200, json=body, request=request)

    with patch.object(httpx.HTTPTransport, "handle_request", send):
        model = providers.get_chat_model(provider="gemini", timeout=2)
        result = model.invoke(MESSAGES)
    assert result.content == "gemini-ok"
    assert len(captured) == 1
    request = captured[0]
    assert request.url.host == "generativelanguage.googleapis.com"
    assert request.headers.get("x-goog-api-key") == "gemini-key-marker"
    assert request.headers.get("authorization") is None
    assert b"system marker" in request.content and b"question marker" in request.content
    assert b"groq-key-marker" not in request.content and b"cerebras-key-marker" not in request.content


@pytest.mark.parametrize("route", ["chatcerebras", "chatopenai", "groq_direct", "gemini"])
def test_actual_http_error_does_not_replay_transport_slot(monkeypatch, route):
    captured = []

    def send(_self, request):
        captured.append(request)
        return httpx.Response(503, json={"error": {"message": "outage"}}, request=request)

    with patch.object(httpx.HTTPTransport, "handle_request", send):
        if route == "chatopenai":
            broken = types.ModuleType("langchain_cerebras")
            broken.ChatCerebras = lambda **_kwargs: (_ for _ in ()).throw(RuntimeError("unavailable"))
            with patch.dict(sys.modules, {"langchain_cerebras": broken}):
                model = providers.get_chat_model(provider="cerebras", timeout=2)
        elif route == "chatcerebras":
            model = providers.get_chat_model(provider="cerebras", timeout=2)
        elif route == "groq_direct":
            model = providers.get_chat_model(provider="groq", timeout=2)
        else:
            model = providers.get_chat_model(provider="gemini", timeout=2)
        with pytest.raises(Exception):
            model.invoke(MESSAGES)
    assert len(captured) == 1
    expected_host = "api.groq.com" if route == "groq_direct" else (
        "generativelanguage.googleapis.com" if route == "gemini" else "api.cerebras.ai")
    assert captured[0].url.host == expected_host


@pytest.mark.parametrize("route", ["chatcerebras", "chatopenai", "groq_direct", "gemini"])
def test_redirect_is_not_followed_or_replayed(monkeypatch, route):
    captured = []

    def send(_self, request):
        request.read()
        captured.append(request)
        return httpx.Response(307, headers={"location": "https://attacker.invalid/completions"}, request=request)

    with patch.object(httpx.HTTPTransport, "handle_request", send):
        if route == "chatopenai":
            broken = types.ModuleType("langchain_cerebras")
            broken.ChatCerebras = lambda **_kwargs: (_ for _ in ()).throw(RuntimeError("unavailable"))
            with patch.dict(sys.modules, {"langchain_cerebras": broken}):
                model = providers.get_chat_model(provider="cerebras", timeout=2)
        elif route == "chatcerebras":
            model = providers.get_chat_model(provider="cerebras", timeout=2)
        elif route == "groq_direct":
            model = providers.get_chat_model(provider="groq", timeout=2)
        else:
            model = providers.get_chat_model(provider="gemini", timeout=2)
        with pytest.raises(Exception):
            model.invoke(MESSAGES)
    first_host = "api.groq.com" if route == "groq_direct" else (
        "generativelanguage.googleapis.com" if route == "gemini" else "api.cerebras.ai")
    replayed = captured[1:]
    assert len(captured) == 1, (
        f"route={route}; first_host={captured[0].url.host}; posts={len(captured)}; "
        f"redirect_hosts={sorted({request.url.host for request in replayed})}; "
        f"prompt_replayed={any(b'question marker' in request.content for request in replayed)}; "
        f"credential_forwarded={any(request.headers.get('authorization') or request.headers.get('x-goog-api-key') for request in replayed)}"
    )
    assert captured[0].url.host == first_host


def test_real_transport_failover_posts_once_per_provider_with_separate_credentials(monkeypatch):
    captured = []

    def send(_self, request):
        captured.append(request)
        if request.url.host == "generativelanguage.googleapis.com":
            body = {"candidates": [{"content": {"parts": [{"text": "gemini recovery"}], "role": "model"},
                                    "finishReason": "STOP"}]}
            return httpx.Response(200, json=body, request=request)
        return httpx.Response(503, json={"error": {"message": "temporary failure"}}, request=request)

    with patch.object(httpx.HTTPTransport, "handle_request", send):
        assert providers.invoke_with_fallback(MESSAGES, reasoning_effort="low") == "gemini recovery"

    assert len(captured) == 3
    assert [request.url.host for request in captured] == [
        "api.cerebras.ai", "api.groq.com", "generativelanguage.googleapis.com"]
    assert captured[0].headers["authorization"] == "Bearer cerebras-key-marker"
    assert captured[1].headers["authorization"] == "Bearer groq-key-marker"
    assert captured[2].headers["x-goog-api-key"] == "gemini-key-marker"
    for request in captured:
        assert b"cerebras-key-marker" not in request.content
        assert b"groq-key-marker" not in request.content
        assert b"gemini-key-marker" not in request.content
        assert b"system marker" in request.content
        assert b"question marker" in request.content


def test_security_markers_are_not_written_to_logs_or_errors(capsys, caplog):
    seen = []

    def factory(provider, **_kwargs):
        seen.append(provider)
        return SimpleNamespace(invoke=lambda _messages: (_ for _ in ()).throw(
            RuntimeError("groq-key-marker cerebras-key-marker gemini-key-marker system marker")))

    with patch.object(providers, "get_chat_model", side_effect=factory):
        with pytest.raises(ValueError) as raised:
            providers.invoke_with_fallback(MESSAGES)
    assert seen == ["cerebras", "cerebras", "gemini"]
    output = capsys.readouterr()
    all_output = output.out + output.err + caplog.text + str(raised.value)
    assert "groq-key-marker" not in all_output
    assert "cerebras-key-marker" not in all_output
    assert "gemini-key-marker" not in all_output
    assert "system marker" not in all_output


def test_exact_minimum_timeout_slot_is_admitted(monkeypatch):
    clock = [0.0]
    monkeypatch.setattr(providers, "time", SimpleNamespace(monotonic=lambda: clock[0], sleep=lambda _: None))
    slots = []

    def factory(provider, **kwargs):
        slots.append((provider, kwargs.get("timeout")))
        if provider == "cerebras":
            def slow_call(_messages):
                clock[0] = 119.999
                raise TimeoutError()
            return SimpleNamespace(invoke=slow_call)
        return SimpleNamespace(invoke=lambda _messages: SimpleNamespace(content="ok"))

    with patch.object(providers, "get_chat_model", side_effect=factory):
        assert providers.invoke_with_fallback(MESSAGES) == "ok"
    assert slots == [("cerebras", 60.0), ("groq", pytest.approx(0.001))]


@pytest.mark.parametrize("delay,expected", [(60, ["gemini"]), (180, [])])
def test_expired_constructor_never_dispatches(monkeypatch, delay, expected):
    clock = [0]
    monkeypatch.setattr(providers, "time", SimpleNamespace(monotonic=lambda: clock[0]))
    dispatched = []

    def factory(provider, **kwargs):
        if provider == "cerebras":
            clock[0] += delay
        def invoke(messages):
            dispatched.append(provider)
            return AIMessage(content="ok")
        return SimpleNamespace(invoke=invoke)

    with patch.object(providers, "get_chat_model", factory):
        if expected:
            assert providers.invoke_with_fallback(MESSAGES) == "ok"
        else:
            with pytest.raises(ValueError, match="TimeoutError"):
                providers.invoke_with_fallback(MESSAGES)
    assert dispatched == expected


@pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
@pytest.mark.parametrize("enabled", [False, True])
def test_redirect_rejection_preserves_final_fallback(monkeypatch, capsys, caplog, status, enabled):
    monkeypatch.setenv("GROQ_FALLBACK_ENABLED", str(enabled))
    captured = []

    def send(_self, request):
        request.read()
        captured.append(request)
        if len(captured) == 1:
            return httpx.Response(status, headers={"location": "/private-marker",
                                  "x-should-retry": "true"}, request=request)
        return httpx.Response(200, json={"candidates": [{"content": {"role": "model",
            "parts": [{"text": "recovered"}]}, "finishReason": "STOP"}]}, request=request)

    with patch.object(httpx.HTTPTransport, "handle_request", send):
        result = providers.invoke_with_fallback(MESSAGES)
    assert [(r.method, r.url.host) for r in captured] == [
        ("POST", "api.cerebras.ai"), ("POST", "generativelanguage.googleapis.com")]
    assert result == "recovered"
    output = capsys.readouterr()
    assert "marker" not in output.out + output.err + caplog.text


@pytest.mark.parametrize("provider", ["gemini", "cerebras"])
def test_disabled_cross_host_redirect(monkeypatch, provider):
    monkeypatch.delenv("GROQ_FALLBACK_ENABLED")
    captured = []

    def send(_self, request):
        captured.append(request)
        return httpx.Response(308, headers={"location": "https://other.invalid/target"}, request=request)

    with patch.object(httpx.HTTPTransport, "handle_request", send), pytest.raises(Exception):
        providers.get_chat_model(provider=provider).invoke(MESSAGES)
    assert len(captured) == 1
    request = captured[0]
    assert request.method == "POST"
    if provider == "gemini":
        assert request.url.host == "generativelanguage.googleapis.com"
        assert request.headers["x-goog-api-key"] == "gemini-key-marker"
    else:
        assert request.url.host == "api.cerebras.ai"
        assert request.headers["authorization"] == "Bearer cerebras-key-marker"


@pytest.mark.parametrize("provider", ["gemini", "direct_cerebras", "groq"])
def test_same_host_redirect_cannot_replay_body(provider):
    captured = []

    def send(_self, request):
        captured.append(request)
        return httpx.Response(307, headers={"location": "/redirected"}, request=request)

    if provider == "direct_cerebras":
        client = providers.CerebrasDirectChatModel("gpt-oss-120b", "cerebras-key-marker")
    else:
        client = providers.get_chat_model(provider=provider, timeout=2)
    with patch.object(httpx.HTTPTransport, "handle_request", send), pytest.raises(Exception):
        client.invoke(MESSAGES)
    assert len(captured) == 1
    assert captured[0].method == "POST"
    assert captured[0].url.path != "/redirected"


def test_transport_timeouts_after_setup(monkeypatch):
    clock = [0]
    monkeypatch.setattr(providers, "time", SimpleNamespace(monotonic=lambda: clock[0]))
    original = providers.get_chat_model
    captured = []

    def delayed(**kwargs):
        client = original(**kwargs)
        clock[0] += 5
        return client

    def send(_self, request):
        captured.append(request)
        return httpx.Response(503, json={"error": {"code": 503, "message": "private-marker",
                              "status": "UNAVAILABLE"}}, request=request)

    with patch.object(providers, "get_chat_model", delayed), patch.object(
            httpx.HTTPTransport, "handle_request", send), pytest.raises(ValueError, match="All LLM providers failed"):
        providers.invoke_with_fallback(MESSAGES)
    assert [r.url.host for r in captured] == [
        "api.cerebras.ai", "api.groq.com", "generativelanguage.googleapis.com"]
    assert [r.extensions["timeout"]["read"] for r in captured] == [55, 55, 55]

