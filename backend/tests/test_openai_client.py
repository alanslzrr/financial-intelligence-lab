"""OpenAIClient against an in-process HTTP transport: no request leaves the test."""
from __future__ import annotations

import json

import httpx
import pytest
from openai import OpenAI

from app.clients.openai_client import OpenAIClient


def completed_response(text: str) -> dict:
    """Minimal Responses API payload: a reasoning item followed by the message."""
    return {
        "id": "resp_1",
        "object": "response",
        "created_at": 0,
        "status": "completed",
        "model": "gpt-5-mini",
        "parallel_tool_calls": False,
        "tool_choice": "auto",
        "tools": [],
        "output": [
            {
                "id": "rs_1",
                "type": "reasoning",
                "summary": [{"type": "summary_text", "text": "Internal reasoning {not json}"}],
            },
            {
                "id": "msg_1",
                "type": "message",
                "role": "assistant",
                "status": "completed",
                "content": [{"type": "output_text", "text": text, "annotations": []}],
            },
        ],
    }


@pytest.fixture
def connect():
    """Build a client whose requests are answered by the given handler."""
    requests: list[httpx.Request] = []

    def _connect(handler) -> tuple[OpenAIClient, list[httpx.Request]]:
        def record(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            return handler(request)

        client = OpenAIClient(api_key="test-key")
        client.client = OpenAI(
            api_key="test-key", http_client=httpx.Client(transport=httpx.MockTransport(record))
        )
        return client, requests

    return _connect


def replying(text: str):
    return lambda request: httpx.Response(200, json=completed_response(text))


@pytest.mark.parametrize(
    "text",
    [
        '{"summary": "ok"}',
        '```json\n{"summary": "ok"}\n```',
        'Here is the result:\n{"summary": "ok"}\nDone.',
    ],
    ids=["plain", "fenced", "surrounded by prose"],
)
def test_structured_reply_is_parsed(connect, text):
    client, requests = connect(replying(text))

    assert client.generate_structured(system="rules", user="data") == {"summary": "ok"}
    body = json.loads(requests[0].content)
    assert body["text"] == {"format": {"type": "json_object"}}
    assert [message["role"] for message in body["input"]] == ["system", "user"]


def test_raw_line_breaks_inside_strings_are_accepted(connect):
    client, _ = connect(replying('{"summary": "first line\nsecond line"}'))

    assert client.generate_structured(system="", user="") == {"summary": "first line\nsecond line"}


@pytest.mark.parametrize(
    "text",
    ['{"summary": "cut', "no json at all", "[1, 2, 3]", "null", ""],
    ids=["truncated", "prose", "array", "null", "empty"],
)
def test_unusable_structured_reply_is_none(connect, text):
    client, _ = connect(replying(text))

    assert client.generate_structured(system="", user="") is None


def timeout(request: httpx.Request) -> httpx.Response:
    raise httpx.ReadTimeout("timed out", request=request)


@pytest.mark.parametrize(
    "handler",
    [timeout, lambda request: httpx.Response(500, json={"error": {"message": "server error"}})],
    ids=["timeout", "server error"],
)
def test_structured_call_fails_after_a_single_request(connect, handler):
    client, requests = connect(handler)

    assert client.generate_structured(system="", user="", timeout_seconds=7.0) is None
    # every caller has a deterministic fallback, so retries would only add latency
    assert len(requests) == 1
    assert requests[0].extensions["timeout"]["read"] == 7.0


def test_free_text_reply_ignores_reasoning(connect):
    client, _ = connect(replying("  Momentum is positive.  "))

    assert client.generate_analysis("prompt") == "Momentum is positive."


def test_free_text_client_error_is_none(connect):
    client, _ = connect(lambda request: httpx.Response(400, json={"error": {"message": "bad request"}}))

    assert client.generate_analysis("prompt") is None


def test_without_a_key_no_request_is_made():
    client = OpenAIClient()

    assert not client.is_available()
    assert client.generate_structured(system="", user="") is None
    assert client.generate_analysis("prompt") is None
