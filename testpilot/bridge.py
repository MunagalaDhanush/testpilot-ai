"""How the website talks to the engine: one function that takes and returns JSON."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from .advise import advise, facts, reply
from .help import HELP
from .samples import SAMPLES, sample
from .session import Session

_open: dict[str, Session | None] = {"session": None}


def _session() -> Session:
    s = _open["session"]
    if s is None:
        raise ValueError("Nothing is open.")
    return s


def _start(p: dict[str, Any]) -> Any:
    s = Session(p["files"], p.get("before"), p.get("focus"))
    s.restore(p.get("saved") or {})
    s.too_slow = set(p.get("slow") or [])
    _open["session"] = s
    return s.outline()


def _close(_: dict[str, Any]) -> Any:
    _open["session"] = None


METHODS: dict[str, Callable[[dict[str, Any]], Any]] = {
    "open": _start,
    "close": _close,
    "samples": lambda p: [{"id": k, "title": v["title"], "about": v["about"]} for k, v in SAMPLES.items()],
    "sample": lambda p: sample(p["name"]),
    "help": lambda p: [{"topic": t, "question": q, "answer": a} for t, q, a in HELP],
    "explore": lambda p: _session().explore(p["id"]),
    "envelope": lambda p: _session().envelope(p["id"]),
    "answer": lambda p: _session().answer(p["finding"], p["answer"], p.get("expected", "")),
    "try": lambda p: _session().try_call(p["id"], p["text"]),
    "consider": lambda p: _session().consider(p["id"], p["ideas"]),
    "strength": lambda p: _session().strength(p["id"]),
    "adopt": lambda p: _session().adopt(p["id"], p.get("plant")),
    "compare": lambda p: _session().compare(),
    "summary": lambda p: _session().summary(),
    "tests": lambda p: _session().tests(),
    "check": lambda p: _session().check(),
    "comment": lambda p: _session().comment(),
    "message": lambda p: _session().message(p["finding"]),
    "report": lambda p: _session().report(p.get("title") or "Results"),
    "update": lambda p: _session().update(p["path"], p["source"]),
    "fix": lambda p: _session().try_fix(p["id"], p["source"]),
    "save": lambda p: _session().save(),
    "facts": lambda p: facts(_session(), p.get("id")),
    "advise": lambda p: advise(_open["session"], p["place"], p.get("id")),
    "reply": lambda p: reply(_open["session"], p["question"], p["place"], p.get("id")),
}


def call(method: str, payload: str) -> str:
    try:
        return json.dumps({"ok": METHODS[method](json.loads(payload))})
    except Exception as e:
        return json.dumps({"error": f"{type(e).__name__}: {e}"})
