"""Rank functions by how much a mistake in them could hurt. The parts add up, and each has a reason."""

from __future__ import annotations

import re
from typing import Any

from .model import Function

CAREFUL = [
    (
        re.compile(r"price|pay|charge|refund|invoice|tax|fee|discount|balance|total|cost|rate", re.I),
        "handles money",
    ),
    (re.compile(r"password|token|auth|login|permission|secret|encrypt|decrypt|admin", re.I), "guards access"),
    (re.compile(r"delete|remove|drop|purge|cancel", re.I), "takes something away"),
    (re.compile(r"date|time|zone|deadline|expire|duration", re.I), "works with dates or time"),
]


def risk(fn: Function, functions: list[Function], changed: bool = False) -> dict[str, Any]:
    parts: list[tuple[int, str]] = []
    if fn.complexity > 1:
        parts.append(
            (
                min(36, (fn.complexity - 1) * 6),
                f"{fn.complexity - 1} {'decision' if fn.complexity == 2 else 'decisions'} in the code",
            )
        )
    users = [
        f.name for f in functions if f.id != fn.id and any(c.split(".")[-1] == fn.short for c in f.calls)
    ]
    if users:
        parts.append(
            (
                min(20, 8 * len(users)),
                f"used by {users[0] if len(users) == 1 else f'{len(users)} other functions'}",
            )
        )
    for pattern, why in CAREFUL:
        if pattern.search(fn.name) or pattern.search(fn.doc.split("\n")[0]):
            parts.append((20, why))
            break
    if changed:
        parts.append((30, "changed in this request"))
    if not fn.doc:
        parts.append((6, "has no description"))
    if any(not p.kind.sure for p in fn.params):
        parts.append((6, "has no type hints"))
    parts.sort(reverse=True)
    score = min(100, 6 + sum(p for p, _ in parts))
    level = "high" if score >= 55 else "medium" if score >= 30 else "low"
    return {"score": score, "level": level, "reasons": [w for _, w in parts]}
