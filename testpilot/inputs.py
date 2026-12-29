"""Choose values to try. Every value is source text, so a call can always be written down."""

from __future__ import annotations

import ast
import itertools
import random
import re
from collections.abc import Iterator

from .model import Case, Function, Kind, Param

WORDS = [
    "'apple'",
    "'Green Apple'",
    "''",
    "' '",
    "'a'",
    "'ABC'",
    "'abc123'",
    "'two  spaces'",
    "'  padded  '",
    "'café'",
    "'a-b_c'",
    "'line\\nbreak'",
    "'12'",
]
POOLS: dict[str, list[str]] = {
    "int": ["3", "1", "0", "-1", "2", "10", "7", "100", "-5", "1000"],
    "float": [
        "2.5",
        "1.0",
        "0.0",
        "-1.0",
        "0.5",
        "10.0",
        "0.25",
        "0.75",
        "0.9",
        "100.0",
        "-0.5",
        "3.333",
        "1000.0",
    ],
    "money": ["100.0", "19.99", "0.0", "1.0", "0.01", "250.0", "-10.0", "49.995", "1000.0"],
    "whole money": ["100", "20", "0", "1", "250", "-10", "1000"],
    "percent": ["10.0", "0.0", "50.0", "100.0", "150.0", "-10.0", "33.3", "5.0"],
    "whole percent": ["10", "0", "50", "100", "150", "-10", "33", "5"],
    "bool": ["False", "True"],
    "str": WORDS,
    "email": [
        "'ana@example.com'",
        "'ANA@Example.com'",
        "''",
        "'no-at-sign'",
        "'a@b'",
        "' ana@example.com '",
        "'a@b@c.com'",
        "'@example.com'",
    ],
    "url": [
        "'https://example.com/page'",
        "'http://example.com'",
        "''",
        "'example.com'",
        "'https://example.com/?a=1&b=2'",
    ],
    "bytes": ["b'data'", "b''", "b'\\x00\\xff'"],
    "none": ["None"],
    "date": [
        "date(2026, 3, 14)",
        "date(2026, 1, 1)",
        "date(2024, 2, 29)",
        "date(2026, 12, 31)",
        "date(2026, 3, 15)",
    ],
    "datetime": [
        "datetime(2026, 3, 14, 9, 30)",
        "datetime(2026, 1, 1, 0, 0)",
        "datetime(2024, 2, 29, 23, 59, 59)",
        "datetime(2026, 3, 15, 18, 0)",
    ],
    "time": ["time(9, 30)", "time(0, 0)", "time(23, 59)"],
    "timedelta": [
        "timedelta(days=1)",
        "timedelta(0)",
        "timedelta(hours=2)",
        "timedelta(days=-1)",
        "timedelta(days=30)",
    ],
    "Decimal": ["Decimal('10.00')", "Decimal('0')", "Decimal('19.99')", "Decimal('-1')", "Decimal('0.005')"],
    "Fraction": ["Fraction(1, 2)", "Fraction(0, 1)", "Fraction(-3, 4)"],
    "callable": ["str", "len", "bool"],
}
NUMBERS = {"int", "float", "money", "whole money", "percent", "whole percent"}
WHOLE = {"int", "whole money", "whole percent"}


def is_number(text: str) -> bool:
    try:
        float(text)
    except ValueError:
        return False
    return True


def around(text: str, whole: bool) -> list[str]:
    """The value itself, and the values just under and just over it."""
    if whole:
        n = int(ast.literal_eval(text))  # not through float, which rounds very large numbers
        return [str(n), str(n - 1), str(n + 1)]
    x = float(text)
    step = 0.01 if abs(x) >= 0.1 or x == 0 else abs(x) / 10
    return [repr(x), repr(round(x - step, 6)), repr(round(x + step, 6))]


def fits(kind: Kind, text: str) -> bool:
    if is_number(text):
        return kind.name in NUMBERS
    return text[:1] in "'\"" and kind.name in ("str", "any", "email", "url")


LETTERS = "correcthorsebatterystaplemountainriver"
OMIT = ""  # the parameter is left out, so its default is used


PATTERN = re.compile(r"[\\^$*+?\[\]{}|]")  # part of a regular expression, not a word people type


def _of_length(near: tuple[str, ...], build) -> list[str]:  # type: ignore[no-untyped-def]
    sizes = [int(n[4:]) for n in near if n.startswith("len:")]
    return [build(k) for n in sizes for k in (n, n - 1, n + 1) if 0 <= k <= 38]


def pool(kind: Kind, near: tuple[str, ...] = (), seen: tuple[str, ...] = (), depth: int = 0) -> list[str]:
    """Values for one parameter, most ordinary first. `near` comes from comparisons on this very
    parameter, and `seen` from anywhere in the function."""
    name = kind.name
    out: list[str] = []
    lengths, near = near, tuple(n for n in near if not n.startswith("len:"))
    if name == "choice":
        return list(kind.options)
    if name == "union":
        pools = [pool(k, near, seen, depth) for k in kind.inner]
        return _unique(v for row in itertools.zip_longest(*pools) for v in row if v is not None)
    if name in ("any", "int") and near and all(n[0] in "'\"" for n in near):
        return _unique([*near, *POOLS["str"][:6]])
    if name == "any":
        limits = 3 * len({v for v in (*near, *seen) if is_number(v)})
        return _unique([*pool(Kind("int"), near, seen, depth)[: 6 + limits], *POOLS["str"][:4]])
    if name in POOLS:
        out = list(POOLS[name])
        extra = [
            v
            for t in (*near, *seen)
            if fits(kind, t) and not (name == "str" and t in seen and t not in near and PATTERN.search(t))
            for v in (around(t, name in WHOLE) if name in NUMBERS else [t])
        ]
        if name in NUMBERS:
            return _unique([out[0], *extra[: 3 * len(near)], *out[1:], *extra[3 * len(near) :]])[:48]
        words = [e for e in extra if e not in out]
        bits = [ast.literal_eval(w) for w in words[:6]]
        mixed = [repr(f"{n}{b}") for b in bits if b.isalpha() and len(b) < 4 for n in (5,)]
        mixed += [repr(f"a{b}b") for b in bits if 0 < len(b) < 4]
        if name != "str":
            return _unique([*out, *words])
        sized = _of_length(lengths, lambda n: repr(LETTERS[:n]))
        if kind.options:
            out = [*kind.options, *out[2:]]
        texts = [n for n in near if n[0] in "'\""]
        return _unique([*texts, *out[:2], *sized, *words, *mixed, *out[2:]])
    if depth > 3:
        return ["None"]
    if name in ("list", "tuples", "set", "iterator"):
        inner = pool(kind.inner[0] if kind.inner else Kind("int"), near, seen, depth + 1)
        rows = [*_rows(inner), *_of_length(lengths, lambda n: (inner * 40)[:n])]
        if name == "list":
            return [f"[{', '.join(r)}]" for r in rows]
        if name == "tuples":
            return [f"({', '.join(r)}{',' if len(r) == 1 else ''})" for r in rows]
        if name == "iterator":
            return [f"iter([{', '.join(r)}])" for r in rows]
        return _unique(f"{{{', '.join(_unique(r))}}}" if r else "set()" for r in rows)
    if name == "tuple":
        pools = [pool(k, near, seen, depth + 1) for k in kind.inner or (Kind("int"), Kind("int"))]
        return [f"({', '.join(r)}{',' if len(r) == 1 else ''})" for r in _vary(pools)]
    if name == "dict":
        if kind.fields:
            return _records(kind, near, seen, depth, "{", "}", lambda k, v: f"{k!r}: {v}", drop=True)
        key = pool(kind.inner[0] if kind.inner else Kind("str"), (), seen, depth + 1)[:4]
        value = pool(kind.inner[1] if len(kind.inner) > 1 else Kind("int"), near, seen, depth + 1)
        key = [k for k in key if k not in ("''", "' '")] or ["'a'"]
        while len(key) < 3:
            key.append(repr(f"key{len(key)}") if key[0][0] in "'\"" else str(len(key) + 10))
        out = [f"{{{key[0]}: {value[0]}, {key[1]}: {value[1 % len(value)]}}}", "{}"]
        out += [f"{{{key[0]}: {v}}}" for v in value[:8]]
        out.append(
            f"{{{', '.join(f'{k}: {v}' for k, v in zip(key[:3], itertools.cycle(value), strict=False))}}}"
        )
        return _unique(out)
    if name == "record":
        return _records(kind, near, seen, depth, "SimpleNamespace(", ")", lambda k, v: f"{k}={v}", drop=False)
    if name == "object":
        return _records(
            kind, near, seen, depth, f"{kind.options[0]}(", ")", lambda k, v: f"{k}={v}", drop=False
        )
    return ["None"]


def _rows(inner: list[str]) -> list[list[str]]:
    a, b, c = (inner * 3)[:3]
    rows = [[a, b, c], [a], [], [a, a], [a, b], [c, b, a], inner[:5]]
    rows += [[v] for v in inner[1:9]]
    rows += [[v, a] for v in inner[2:7]]
    return rows


def _vary(pools: list[list[str]]) -> list[list[str]]:
    """The plain row first, then rows that differ from it in one place."""
    base = [p[0] for p in pools]
    out = [base]
    for depth in range(1, 14):
        for i, p in enumerate(pools):
            if depth < len(p):
                out.append([*base[:i], p[depth], *base[i + 1 :]])
    return out


def _records(kind: Kind, near, seen, depth, start, end, pair, drop) -> list[str]:  # type: ignore[no-untyped-def]
    names = [n for n, _ in kind.fields]
    pools = [pool(k, near, seen, depth + 1) for _, k in kind.fields]
    if not names:
        return [start + end]
    rows = [
        start + ", ".join(pair(n, v) for n, v in zip(names, r, strict=True)) + end for r in _vary(pools)[:40]
    ]
    if drop:
        rows.append("{}")
    return _unique(rows)


def _unique(items) -> list[str]:  # type: ignore[no-untyped-def]
    return list(dict.fromkeys(items))


class Supply:
    """All the values for one function, and ways to combine them."""

    def __init__(self, fn: Function, seen: list[str], seed: int = 7) -> None:
        self.fn = fn
        self.random = random.Random(seed)
        self.params = [*fn.make, *fn.params]  # a method also needs values for building its object
        self.built = len(fn.make)
        self.pools = [self._pool(p, tuple(seen)) for p in self.params]

    def _pool(self, p: Param, seen: tuple[str, ...]) -> list[str]:
        out = pool(p.kind, p.near, seen)
        if p.default is not None:
            out = [OMIT, *(v for v in out if v != p.default)]
        return out

    def case(self, values: list[str]) -> Case:
        pairs = [(p.name, v) for p, v in zip(self.params, values, strict=True)]
        # Position-only values cannot skip one, so the skipped one gets its default.
        last = max(
            (
                i
                for i, (p, v) in enumerate(zip(self.params, values, strict=True))
                if p.position_only and v != OMIT
            ),
            default=-1,
        )
        pairs = [
            (n, self.params[i].default or v) if v == OMIT and i < last else (n, v)
            for i, (n, v) in enumerate(pairs)
        ]
        return Case(
            args=tuple(x for x in pairs[self.built :] if x[1] != OMIT),
            make=tuple(x for x in pairs[: self.built] if x[1] != OMIT),
        )

    def values(self, case: Case) -> list[str]:
        made, given = dict(case.make), dict(case.args)
        return [(made if i < self.built else given).get(p.name, OMIT) for i, p in enumerate(self.params)]

    def rank(self, case: Case) -> int:
        """0 for the most ordinary call. Values early in each pool are the ones people use."""
        total = 0
        for v, p in zip(self.values(case), self.pools, strict=True):
            total += min(p.index(v), 40) if v in p else 1 + len(v) // 8
        return total

    def cases(self) -> Iterator[Case]:
        """Ordinary calls first, then one change at a time, then random mixes, without end."""
        if not self.pools:
            yield Case(())
            return
        base = [p[0] for p in self.pools]
        yield self.case(base)
        longest = max(map(len, self.pools))
        for i in range(1, longest):
            for k, p in enumerate(self.pools):
                if i < len(p):
                    yield self.case([*base[:k], p[i], *base[k + 1 :]])
        if len(self.pools) == 1:
            return
        for _ in range(20_000):
            yield self.case([self.random.choice(p) for p in self.pools])

    def near(self, case: Case) -> Iterator[Case]:
        """Small steps away from a call that found something new."""
        values = self.values(case)
        for k, v in enumerate(values):
            for w in self._steps(v, k):
                yield self.case([*values[:k], w, *values[k + 1 :]])

    def _steps(self, text: str, k: int) -> list[str]:
        if is_number(text):
            whole = "." not in text and "e" not in text
            return around(text, whole)[1:]
        return self.random.sample(self.pools[k], min(3, len(self.pools[k])))


def from_call(fn: Function, text: str) -> Case | None:
    """Read `discounted(100, percent=10)` from a docstring as a case. None when it is something else."""
    try:
        node = ast.parse(text, mode="eval").body
    except SyntaxError:
        return None
    if not isinstance(node, ast.Call):
        return None
    name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", "")
    if name != fn.short or any(isinstance(a, ast.Starred) for a in node.args):
        return None
    given = {p.name: ast.unparse(a) for p, a in zip(fn.params, node.args, strict=False)}
    given |= {k.arg: ast.unparse(k.value) for k in node.keywords if k.arg}
    if len(node.args) > len(fn.params) or not set(given) <= {p.name for p in fn.params}:
        return None
    make: tuple[tuple[str, str], ...] = ()
    if fn.make or fn.owner:
        built = node.func.value if isinstance(node.func, ast.Attribute) else None
        if not (isinstance(built, ast.Call) and getattr(built.func, "id", "") == fn.owner):
            return None
        pairs = {p.name: ast.unparse(a) for p, a in zip(fn.make, built.args, strict=False)}
        pairs |= {k.arg: ast.unparse(k.value) for k in built.keywords if k.arg}
        make = tuple(pairs.items())
    if any(p.name not in given and p.default is None for p in fn.params):
        return None
    return Case(args=tuple((p.name, given[p.name]) for p in fn.params if p.name in given), make=make)
