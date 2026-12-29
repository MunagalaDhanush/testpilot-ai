"""Draw how a function behaves: its result over a grid of inputs, with the way each call took.

Test pilots call the region where an aircraft is known to behave its envelope. This is the same idea.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .explore import shape
from .inputs import LETTERS, NUMBERS, WHOLE, Supply, is_number
from .labels import words
from .model import Case, Function, Param
from .sandbox import Caller

STEPS = 26
USUAL = {
    "money": (0.0, 200.0),
    "whole money": (0.0, 200.0),
    "percent": (-20.0, 160.0),
    "whole percent": (-20.0, 160.0),
    "int": (-4.0, 21.0),
    "float": (-2.0, 10.5),
}


@dataclass
class Axis:
    name: str
    values: list[str]  # source text
    marks: list[str]  # what a person reads
    numeric: bool


def axis(p: Param, limits: list[str]) -> Axis | None:
    """How to spread one parameter along an axis. None for lists and other shapes."""
    kind = p.kind
    if kind.name == "union":
        kind = next((k for k in kind.inner if k.name != "none"), kind)
    if kind.name in NUMBERS:
        near = [float(n) for n in (p.near or limits) if is_number(n) and abs(float(n)) < 1e6]
        if p.kind.name in ("percent", "whole percent"):
            near = [n for n in near if n > 0]
        low, high = USUAL[kind.name]
        top = max(near, default=0.0)
        if top > 1 and p.near:
            low, high = -top * 0.2, top * 1.6
        whole = kind.name in WHOLE
        step = (high - low) / (STEPS - 1)
        spots = {round(low + i * step, 0 if whole else 2) for i in range(STEPS)} | {
            n for n in near if low <= n <= high
        }
        ordered = sorted(spots)
        values = [str(int(v)) if whole else repr(float(v)) for v in ordered]
        return Axis(p.name, values, [f"{float(v):g}" for v in values], True)
    if kind.name == "bool":
        return Axis(p.name, ["False", "True"], ["off", "on"], False)
    if kind.name == "choice":
        return Axis(
            p.name, list(kind.options)[:8], [o.split(".")[-1].strip("'\"") for o in kind.options[:8]], False
        )
    texts = [n for n in p.near if n[0] in "'\""]
    if kind.name == "str" and texts:
        return Axis(p.name, [*texts[:7], "'other'"], [*(t[1:-1] for t in texts[:7]), "anything else"], False)
    sizes = [int(n[4:]) for n in p.near if n.startswith("len:")]
    if kind.name == "str" and sizes:
        top = min(max(int(max(sizes) * 1.6), 4), len(LETTERS))
        return Axis(
            p.name, [repr(LETTERS[:n]) for n in range(top + 1)], [str(n) for n in range(top + 1)], True
        )
    return None


def envelope(call: Caller, fn: Function, supply: Supply, limits: list[str]) -> dict[str, Any] | None:
    """The grid for the first two parameters that can be spread out. The others keep ordinary values."""
    found = [(p, line) for p in fn.params if (line := axis(p, limits))]
    if not found or not any(a.numeric for _, a in found):
        return None
    found.sort(key=lambda x: (not x[1].numeric, x[0].default is not None))
    x = found[0][1]
    y = found[1][1] if len(found) > 1 else None
    base = next(iter(supply.cases()))
    rest = [(p.name, dict(base.args).get(p.name, "")) for p in fn.params]
    classes: dict[tuple[Any, ...], dict[str, Any]] = {}
    names: dict[str, int] = {}
    heights: list[list[float | None]] = []
    ways: list[list[int]] = []
    texts: list[list[str]] = []
    numeric = True
    for b in y.values if y else [""]:
        height: list[float | None] = []
        way: list[int] = []
        text: list[str] = []
        for a in x.values:
            given = {x.name: a} | ({y.name: b} if y else {})
            case = Case(tuple((n, given.get(n, v)) for n, v in rest if given.get(n, v) != ""), base.make)
            o = call(case)
            key = shape(o)
            if key not in classes:
                classes[key] = {
                    "how": o.how,
                    "type": o.type if o.how == "raised" else "",
                    "on_purpose": o.on_purpose,
                    "example": o.value or o.message,
                }
            way.append(list(classes).index(key))
            text.append(o.value if o.how == "returned" else o.type)
            if o.how != "returned":
                height.append(None)
            elif is_number(o.value):
                height.append(float(o.value))
            else:
                numeric = False
                names.setdefault(o.value, len(names))
                height.append(float(names[o.value]))
        heights.append(height)
        ways.append(way)
        texts.append(text)
    if not numeric and len(names) > 9:
        return None
    return {
        "x": {
            "name": words(x.name),
            "marks": x.marks,
            "numeric": x.numeric,
            "length": x.values[0] in ("''",) and x.numeric,
        },
        "y": {"name": words(y.name), "marks": y.marks, "numeric": y.numeric} if y else None,
        "height": heights,
        "way": ways,
        "text": texts,
        "ways": list(classes.values()),
        "answers": [] if numeric else list(names),
        "fixed": [[words(n), v] for n, v in rest if v and n != x.name and (not y or n != y.name)],
    }
