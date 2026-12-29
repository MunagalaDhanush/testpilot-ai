import asyncio
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from server.app import Limiter, create_app
from server.gemini import Gemini, ModelError, from_environment

SOURCE = 'def fee(days: int) -> int:\n    """Free from 7 days."""\n    return 0 if days > 7 else 5'


class Fake:
    name, free = "fake", True

    def __init__(self, reply=None, error=None):
        self.reply, self.error, self.prompts = reply or {}, error, []

    async def ask(self, rules, prompt, shape):
        self.prompts.append(prompt)
        if self.error:
            raise ModelError(self.error)
        return self.reply


def client(model, limiter=None):
    return TestClient(create_app(model, limiter), headers={"origin": "http://testserver"})


def test_health_without_a_key():
    assert client(None).get("/api/health").json()["ai"] is False
    assert client(None).post("/api/ask", json={"question": "hello"}).status_code == 503


def test_ideas_keep_only_plain_calls_with_a_real_quote():
    idea = {"call": "fee(7)", "expected": "0", "quote": "Free from 7 days", "why": "Seven days is free."}
    model = Fake(
        {
            "ideas": [
                idea,
                {**idea, "quote": "Free from 9 days"},
                {**idea, "call": "fee(open('x'))[0]"},
                {**idea, "call": "other(7)"},
                {**idea, "call": "fee(3 + 4)"},
                {"call": "fee(1)"},
            ]
        }
    )
    data = client(model).post("/api/ideas", json={"source": SOURCE, "name": "fee"}).json()
    assert [i["call"] for i in data["ideas"]] == ["fee(7)"]
    assert data["removed"] == 4


@pytest.mark.parametrize(
    ("text", "status"),
    [
        ("def fee(days):\n    return 0", 200),
        ("```python\ndef fee(days):\n    return 0\n```", 200),
        ("import os\ndef fee(days):\n    return 0", 502),
        ("def other():\n    return 0", 502),
        ("not python", 502),
    ],
)
def test_a_fix_must_be_the_same_single_function(text, status):
    body = {"source": SOURCE, "wrong": [{"call": "fee(7)", "now": "5", "want": "0"}]}
    assert client(Fake({"source": text, "note": "n"})).post("/api/fix", json=body).status_code == status


def test_answers_need_a_real_quote_and_known_numbers():
    model = Fake(
        {
            "statements": [
                {"text": "It gives 5 for 7 days.", "source": 1, "quote": "fee(7) gives 5"},
                {"text": "It gives 6.", "source": 1, "quote": "fee(7) gives 5"},
                {"text": "It is wrong.", "source": 1, "quote": "this was never said"},
                {"text": "Odd.", "source": 0, "quote": "fee(7) gives 5"},
                {"text": "Odd.", "source": 999, "quote": "fee(7) gives 5"},
            ],
            "next": ["Why?", "x" * 500],
        }
    )
    data = (
        client(model)
        .post("/api/ask", json={"question": "What about it?", "facts": ["fee(7) gives 5."]})
        .json()
    )
    assert [p["text"] for p in data["parts"]] == ["It gives 5 for 7 days."]
    assert (data["removed"], data["next"]) == (4, ["Why?"])


def test_failures_are_explained_and_nothing_private_is_logged(caplog):
    r = client(Fake(error="The AI limit was reached.")).post(
        "/api/ask", json={"question": "my secret question"}
    )
    assert (r.status_code, r.json()["error"]) == (502, "The AI limit was reached.")
    assert "secret" not in caplog.text


def test_other_websites_are_refused():
    app = client(Fake())
    assert (
        app.post("/api/ask", json={"question": "hi"}, headers={"origin": "https://evil.example"}).status_code
        == 403
    )
    assert (
        app.post("/api/ask", json={"question": "hi"}, headers={"sec-fetch-site": "cross-site"}).status_code
        == 403
    )
    assert (
        app.post("/api/ask", content="question=hi", headers={"content-type": "text/plain"}).status_code == 415
    )


def test_too_much_text_and_too_many_requests_are_refused():
    app = client(Fake({"statements": [], "next": []}), Limiter(most=3))
    assert app.post("/api/ask", json={"question": "x" * 250_000}).status_code == 413
    codes = [app.post("/api/ask", json={"question": "hi"}).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
    assert app.post("/api/ask", json={"question": ""}).status_code in (400, 429)


def test_the_limit_ends_after_its_window():
    limiter = Limiter(most=1, window=10)
    assert [limiter.allow("a", 0), limiter.allow("a", 5), limiter.allow("b", 5), limiter.allow("a", 11)] == [
        True,
        False,
        True,
        True,
    ]


def test_gemini_sends_the_key_in_a_header_and_reads_the_reply():
    seen = {}

    def answer(request):
        seen["url"], seen["key"] = str(request.url), request.headers["x-goog-api-key"]
        return httpx.Response(
            200, json={"candidates": [{"content": {"parts": [{"text": json.dumps({"a": 1})}]}}]}
        )

    model = Gemini("k", "m", True, httpx.AsyncClient(transport=httpx.MockTransport(answer)))
    assert asyncio.run(model.ask("r", "p", {})) == {"a": 1}
    assert seen["key"] == "k"
    assert "k" not in seen["url"].split("?")[-1].split("/")[-1].replace("generateContent", "")


@pytest.mark.parametrize(
    ("status", "words"),
    [(429, "limit"), (404, "not available"), (403, "refused"), (500, "busy"), (400, "could not work")],
)
def test_gemini_errors_become_plain_words(status, words):
    model = Gemini(
        "k",
        "m",
        True,
        httpx.AsyncClient(transport=httpx.MockTransport(lambda _: httpx.Response(status, text="no"))),
    )
    with pytest.raises(ModelError, match=words):
        asyncio.run(model.ask("r", "p", {}))


def test_the_plan_is_free_unless_said_otherwise(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert from_environment() is None
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    assert from_environment().free is True
    monkeypatch.setenv("GEMINI_PAID", "true")
    assert from_environment().free is False


@pytest.mark.parametrize(("first", "calls", "works"), [(503, 2, True), (429, 1, False)])
def test_a_busy_service_gets_a_second_try_and_a_used_up_limit_does_not(first, calls, works):
    seen = []

    def answer(request):
        seen.append(request)
        if len(seen) == 1:
            return httpx.Response(first, text="busy")
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": '{"a": 1}'}]}}]})

    model = Gemini("k", "m", True, httpx.AsyncClient(transport=httpx.MockTransport(answer)))
    model.pause = 0
    if works:
        assert asyncio.run(model.ask("r", "p", {})) == {"a": 1}
    else:
        with pytest.raises(ModelError):
            asyncio.run(model.ask("r", "p", {}))
    assert len(seen) == calls
