"""Turn results into Python source, so they can be shown to a person and written into a test."""

from __future__ import annotations

import dataclasses
import datetime
import decimal
import enum
import fractions
import math
import re
import types
from typing import Any

LIMIT = 2_000  # characters
ADDRESS = re.compile(r" at 0x[0-9a-fA-F]+")


class Unwritable(Exception):
    """The value has no plain source form."""


def to_source(value: Any, names: dict[str, Any] | None = None) -> str:
    """Source text that builds the value again. Raises Unwritable when there is none."""
    text = _write(value, names or {}, 0)
    if len(text) > LIMIT:
        raise Unwritable("too long")
    return text


def describe(value: Any, names: dict[str, Any] | None = None) -> tuple[str, bool]:
    """Source text and True, or the closest description and False."""
    try:
        return to_source(value, names), True
    except Unwritable:
        pass
    try:
        text = repr(value)
    except Exception:
        text = f"<{type(value).__name__}>"
    text = ADDRESS.sub("", text)
    return (text if len(text) <= 300 else text[:297] + "..."), False


def _write(v: Any, names: dict[str, Any], depth: int) -> str:
    if depth > 12:
        raise Unwritable("too deep")
    kind = type(v)
    if v is None or kind in (bool, int, str, bytes):
        if kind is int and abs(v) > 10**60:
            raise Unwritable("too large")
        return repr(v)
    if kind is float:
        if math.isnan(v):
            return "float('nan')"
        if math.isinf(v):
            return "float('inf')" if v > 0 else "float('-inf')"
        return repr(v)

    def inside(items: Any) -> str:
        return ", ".join(_write(x, names, depth + 1) for x in items)

    if kind is list:
        return f"[{inside(v)}]"
    if kind is tuple:
        return f"({inside(v)},)" if len(v) == 1 else f"({inside(v)})"
    if kind in (set, frozenset):
        body = ", ".join(sorted(_write(x, names, depth + 1) for x in v))
        if kind is frozenset:
            return f"frozenset({{{body}}})" if v else "frozenset()"
        return f"{{{body}}}" if v else "set()"
    if isinstance(v, dict) and kind.__name__ in ("dict", "defaultdict", "Counter", "OrderedDict"):
        body = ", ".join(
            f"{_write(k, names, depth + 1)}: {_write(x, names, depth + 1)}" for k, x in v.items()
        )
        return f"{{{body}}}"
    if isinstance(v, enum.Enum):
        _known(kind, names)
        return f"{kind.__name__}.{v.name}"
    if kind in (datetime.date, datetime.datetime, datetime.time, datetime.timedelta):
        if getattr(v, "tzinfo", None) is not None:
            raise Unwritable("time zone")
        return repr(v).removeprefix("datetime.")
    if kind is decimal.Decimal or kind is fractions.Fraction:
        return repr(v)
    if kind is types.SimpleNamespace:
        return (
            f"SimpleNamespace({', '.join(f'{k}={_write(x, names, depth + 1)}' for k, x in vars(v).items())})"
        )
    if dataclasses.is_dataclass(v) and names.get(kind.__name__) is kind:
        parts = []
        for f in dataclasses.fields(v):
            text = _write(getattr(v, f.name), names, depth + 1)
            if f.init:
                parts.append(f"{f.name}={text}")
        return f"{kind.__name__}({', '.join(parts)})"
    if isinstance(v, tuple) and hasattr(kind, "_fields"):
        _known(kind, names)
        pairs = zip(kind._fields, v, strict=True)
        return f"{kind.__name__}({', '.join(f'{k}={_write(x, names, depth + 1)}' for k, x in pairs)})"
    raise Unwritable(kind.__name__)


def _known(kind: type, names: dict[str, Any]) -> None:
    if names.get(kind.__name__) is not kind:
        raise Unwritable(kind.__name__)


def _tools() -> dict[str, Any]:
    return {
        "date": datetime.date,
        "datetime": datetime.datetime,
        "time": datetime.time,
        "timedelta": datetime.timedelta,
        "Decimal": decimal.Decimal,
        "Fraction": fractions.Fraction,
        "SimpleNamespace": types.SimpleNamespace,
    }


TOOLS = _tools()
# Where a test file imports each helper from.
IMPORTS = {
    "date": "datetime",
    "datetime": "datetime",
    "time": "datetime",
    "timedelta": "datetime",
    "Decimal": "decimal",
    "Fraction": "fractions",
    "SimpleNamespace": "types",
}
