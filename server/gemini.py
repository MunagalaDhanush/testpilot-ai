"""Talk to Google Gemini, and accept only replies that have the agreed shape."""

from __future__ import annotations

import json
import os
from typing import Any, Protocol

import httpx

URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class ModelError(Exception):
    """Says what went wrong in words a user can act on."""


class Model(Protocol):
    name: str
    free: bool

    async def ask(self, rules: str, prompt: str, shape: dict[str, Any]) -> dict[str, Any]: ...


class Gemini:
    def __init__(self, key: str, model: str, free: bool, client: httpx.AsyncClient | None = None) -> None:
        self._key, self._model, self.free = key, model, free
        self.name = f"{model} on Google Gemini"
        self._client = client

    async def ask(self, rules: str, prompt: str, shape: dict[str, Any]) -> dict[str, Any]:
        body = {
            "systemInstruction": {"parts": [{"text": rules}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "responseSchema": shape},
        }
        client = self._client or httpx.AsyncClient(timeout=45)
        try:
            # The key goes in a header, so it never shows up in an address or a log.
            reply = await client.post(
                URL.format(model=self._model), json=body, headers={"x-goog-api-key": self._key}
            )
        except httpx.HTTPError:
            raise ModelError("The AI service could not be reached.") from None
        finally:
            if self._client is None:
                await client.aclose()
        if reply.status_code != 200:
            raise ModelError(_explain(reply.status_code, reply.text))
        try:
            parts = reply.json()["candidates"][0]["content"]["parts"]
            data = json.loads("".join(p.get("text", "") for p in parts if not p.get("thought")))
        except (KeyError, IndexError, TypeError, ValueError):
            raise ModelError("The AI service did not give a usable answer.") from None
        if not isinstance(data, dict):
            raise ModelError("The AI service did not give a usable answer.")
        return data


def _explain(status: int, text: str) -> str:
    if status in (400, 401) and "api key" in text.lower():
        return "The AI key was not accepted."
    if status == 403:
        return "The AI service refused the request."
    if status == 404:
        return "This AI model is not available any more."
    if status == 429:
        return "The AI limit was reached. Wait a minute and try again."
    return "The AI service did not give a usable answer."


def from_environment() -> Gemini | None:
    """None when no key is set. Everything except the AI buttons then works the same."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        return None
    model = os.environ.get("ANSWER_MODEL", "").strip() or "gemini-3.5-flash-lite"
    return Gemini(key, model, free=os.environ.get("GEMINI_PAID", "").lower() != "true")
