"""Plain names for calls: "an empty list", "right at 50", "a negative price"."""

from __future__ import annotations

from .inputs import is_number
from .model import Case, Function, Outcome


def words(name: str) -> str:
    return name.replace("_", " ").strip()


def call_text(fn: Function, case: Case) -> str:
    """The call as a person would type it."""
    args = _arguments(
        case.args,
        {p.name for p in fn.params if p.keyword_only},
        {p.name for p in fn.params if p.position_only},
    )
    if not fn.owner:
        return f"{fn.short}({args})"
    built = fn.owner
    if fn.make or case.make:
        built += f"({_arguments(case.make, set())})"
    elif not _on_class(fn):
        built += "()"
    return f"{built}.{fn.short}" if fn.is_property else f"{built}.{fn.short}({args})"


def _on_class(fn: Function) -> bool:
    return "@staticmethod" in fn.source or "@classmethod" in fn.source


def _arguments(pairs: tuple[tuple[str, str], ...], named: set[str], bare: set[str] = frozenset()) -> str:  # type: ignore[assignment]
    """Names are shown when they help: with three or more values, or with a bare True or number after the first."""
    helpful = len(pairs) > 2 or any(v in ("True", "False", "None") for _, v in pairs[1:])
    return ", ".join(
        f"{n}={v}" if n not in bare and (n in named or (helpful and i > 0)) else v
        for i, (n, v) in enumerate(pairs)
    )


def label(fn: Function, case: Case, outcome: Outcome) -> str:
    """What is special about this input, in a few words."""
    notes = [
        n
        for p, (name, v) in zip(_params(fn, case), (*case.make, *case.args), strict=False)
        if (n := _note(words(name), v, p))
    ]
    if not notes:
        if len(case.args) == 1 and not case.make and len(case.args[0][1]) <= 22:
            return f"{words(case.args[0][0])} {case.args[0][1]}"
        return (
            "ordinary values"
            if outcome.how == "returned"
            else "values it refuses"
            if outcome.on_purpose
            else "values that stop it"
        )
    return " and ".join(notes[:2])


def _params(fn: Function, case: Case) -> list[tuple[str, ...]]:
    near = {p.name: tuple(n.removeprefix("len:") for n in p.near) for p in (*fn.make, *fn.params)}
    return [near.get(n, ()) for n, _ in (*case.make, *case.args)]


def _note(name: str, value: str, near: tuple[str, ...]) -> str:
    if value in ("''", '""'):
        return f"empty {name}"
    if value == "' '":
        return f"blank {name}"
    if value in ("[]", "{}", "()", "set()", "iter([])"):
        return f"no {name}" if name.endswith("s") else f"empty {name}"
    if value == "None":
        return f"no {name}"
    if is_number(value):
        x = float(value)
        for n in near:
            if is_number(n):
                limit = float(n)
                gap = abs(x - limit)
                if gap == 0:
                    return f"{name} at {n}"
                if gap <= 1.0 and gap <= max(1.0, abs(limit) * 0.02):
                    return f"{name} just {'under' if x < limit else 'over'} {n}"
        if x < 0:
            return f"negative {name}"
        if x == 0:
            return f"{name} of zero"
        if "percent" in name and x > 100:
            return f"{name} over 100"
    if value[0] in "[(" and value.count(",") == 0 and value not in ("[]", "()"):
        return f"one of the {name}" if name.endswith("s") else f"one item in {name}"
    if value[:1] in "'\"":
        text = value[1:-1]
        if any(n[:1] in "'\"" for n in near):
            return f"{name} {text}" if value in near else f"unknown {name}"
        for n in near:
            if n.isdigit() and abs(len(text) - int(n)) <= 1:
                gap = len(text) - int(n)
                return (
                    f"{name} of {n} letters"
                    if gap == 0
                    else f"{name} just {'under' if gap < 0 else 'over'} {n} letters"
                )
        if text != text.strip():
            return f"spaces around the {name}"
        if "  " in text:
            return f"double space in the {name}"
        if not text.isascii():
            return f"accents in the {name}"
        if "\\n" in text:
            return f"line break in the {name}"
        if text.isupper() and len(text) > 1:
            return f"{name} in capitals"
    if value in ("True", "False") and name:
        return f"{name} {'on' if value == 'True' else 'off'}"
    return ""
