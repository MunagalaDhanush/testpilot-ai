"""Talk to Google Gemini, and accept only replies that have the agreed shape."""

from __future__ import annotations

import asyncio
import json
import logging
import os
from typing import Any, Protocol

import httpx

log = logging.getLogger("testpilot")
URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class ModelError(Exception):
    """Says what went wrong in words a user can act on."""

    def __init__(self, message: str, again: bool = False) -> None:
        super().__init__(message)
        self.again = again  # true when the same request may well work a moment later


class Model(Protocol):
    name: str
    free: bool

    async def ask(self, rules: str, prompt: str, shape: dict[str, Any]) -> dict[str, Any]: ...


class Gemini:
    pause = 1.0  # seconds before the second and last try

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
        client = self._client or httpx.AsyncClient(timeout=25)
        try:
            try:
                return await self._once(client, body)
            except ModelError as e:
                if not e.again:
                    raise
            await asyncio.sleep(self.pause)
            return await self._once(client, body)
        finally:
            if self._client is None:
                await client.aclose()

    async def _once(self, client: httpx.AsyncClient, body: dict[str, Any]) -> dict[str, Any]:
        try:
            # The key goes in a header, so it never shows up in an address or a log.
            reply = await client.post(
                URL.format(model=self._model), json=body, headers={"x-goog-api-key": self._key}
            )
        except httpx.HTTPError:
            raise ModelError("The AI service could not be reached. Try again in a moment.", True) from None
        if reply.status_code != 200:
            log.warning("Gemini answered with status %s", reply.status_code)
            raise ModelError(_explain(reply.status_code, reply.text), reply.status_code >= 500)
        try:
            parts = reply.json()["candidates"][0]["content"]["parts"]
            data = json.loads("".join(p.get("text", "") for p in parts if not p.get("thought")))
        except (KeyError, IndexError, TypeError, ValueError):
            raise ModelError("The AI did not give a usable answer. Try again in a moment.", True) from None
        if not isinstance(data, dict):
            raise ModelError("The AI did not give a usable answer. Try again in a moment.", True)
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
    if status >= 500:
        return "The AI service is busy. Try again in a moment."
    return "The AI service could not work with this request."


def from_environment() -> Gemini | None:
    """None when no key is set. Everything except the AI buttons then works the same."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        return None
    model = os.environ.get("ANSWER_MODEL", "").strip() or "gemini-3.5-flash-lite"
    return Gemini(key, model, free=os.environ.get("GEMINI_PAID", "").lower() != "true")
