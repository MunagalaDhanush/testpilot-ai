"""Rules that spot results a person should look at. None of them decides who is right."""

from __future__ import annotations

import ast
import re
import textwrap
from dataclasses import dataclass, field

from .inputs import from_call, is_number
from .labels import words
from .model import Case, Doubt, Function, Outcome, Trial
from .sandbox import Caller, Project

SURPRISES = {
    "ZeroDivisionError": "It divides by zero",
    "IndexError": "It looks for an item that is not there",
    "KeyError": "It looks for a key that is not there",
    "AttributeError": "It uses something the value does not have",
    "TypeError": "It mixes values that do not fit together",
    "UnboundLocalError": "It uses a name before giving it a value",
    "NameError": "It uses a name that does not exist",
    "RecursionError": "It calls itself without end",
    "OverflowError": "The number gets too large",
    "UnicodeEncodeError": "It cannot handle some letters",
    "InvalidOperation": "The decimal calculation is not possible",
    "StopIteration": "It asks for an item after the last one",
}
NEVER_NEGATIVE = re.compile(
    r"(?:^|_)(?:price|total|cost|fee|amount|discount|tax|shipping|count|qty|quantity|length|size|age|distance|duration|percent|stock|points|score|seconds|minutes|hours|days|refund|charge|average|spent)(?:s|es)?(?:_|$)"
)
MONEY = re.compile(
    r"(?:^|_)(?:price|total|cost|fee|amount|tax|refund|charge|balance|discount|interest|payment|discounted)(?:_|$)"
)
MONEY_TALK = re.compile(r"\b(?:price|cost|amount|total|fee)\b", re.I)
STRICT = re.compile(
    r"\b(?:over|more than|above|greater than|exceeds?|exceeding|older than|longer than|after)\s+\$?(\d+(?:\.\d+)?)(?!\s*(?:or|and)\s+(?:more|over|above|up))",
    re.I,
)
REACHES = re.compile(
    r"\b(?:at least|from|starting at|no less than|minimum(?: of)?)\s+\$?(\d+(?:\.\d+)?)|\$?(\d+(?:\.\d+)?)\s*(?:%|\w+)?(?:\s+\w+)?\s*\b(?:or|and)\s+(?:more|over|above|up|older|longer|later)\b|\$?(\d+(?:\.\d+)?)\+",
    re.I,
)
UNDER = re.compile(
    r"\b(?:under|less than|below|fewer than|younger than|shorter than|before)\s+\$?(\d+(?:\.\d+)?)", re.I
)
UP_TO = re.compile(
    r"\b(?:up to|at most|no more than|maximum(?: of)?|within)\s+\$?(\d+(?:\.\d+)?)|\$?(\d+(?:\.\d+)?)\s*(?:%|\w+)?(?:\s+\w+)?\s*\bor\s+(?:less|fewer|under|below|younger|earlier)\b",
    re.I,
)
RAISES = re.compile(r"\b(?:raises?|throws?)\b[\s:`]*([A-Z]\w+(?:Error|Exception))", re.I)
PAIRS = [
    ("encode", "decode"),
    ("parse", "format"),
    ("to_", "from_"),
    ("serialize", "deserialize"),
    ("dump", "load"),
    ("compress", "decompress"),
    ("encrypt", "decrypt"),
    ("escape", "unescape"),
    ("pack", "unpack"),
]


UNDOES = re.compile(r"encode|format|to_|serialize|dump|escape|pack|compress|encrypt")


@dataclass
class Limit:
    """A limit that the description and the code treat differently."""

    number: str
    quote: str
    includes: bool  # what the words say about the number itself


@dataclass
class Watch:
    """What the rules need to know about a function before judging single calls."""

    project: Project
    fn: Function
    call: Caller
    trials: list[Trial]
    others: list[Function]
    limits: list[Limit] = field(default_factory=list)
    promised: dict[str, str] = field(default_factory=dict)  # call -> documented result
    forgetful: dict[str, str] = field(default_factory=dict)  # call -> the second result
    inverse: Function | None = None
    back: Caller | None = None
    usual: str = ""  # the type most calls return
    mixed: bool = False
    _done: dict[str, list[Doubt]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.limits = _limits(self.fn)
        for e in self.fn.examples:
            case = from_call(self.fn, e.call)
            if case:
                self.promised[case.key] = e.result
        kinds: dict[str, int] = {}
        for t in self.trials:
            if t.outcome.how == "returned":
                kinds[t.outcome.type] = kinds.get(t.outcome.type, 0) + 1
        self.usual = max(kinds, key=lambda k: kinds[k], default="")
        returns = self.fn.returns or ""
        allowed = "None" in returns or "Optional" in returns or "Any" in returns
        self.mixed = "NoneType" in kinds and len(kinds) > 1 and not allowed
        self._repeat()
        self._find_inverse()

    def _repeat(self) -> None:
        """Call the same thing twice. A function that remembers gives a different answer."""
        for t in sorted(self.trials, key=lambda t: t.rank)[:16]:
            again = self.call(t.case, keep=False)
            if not again.same_as(t.outcome):
                # Load the file again, so that the two results come from a clean start.
                fresh = Caller(Project(self.project.files), self.fn)
                fresh(t.case, keep=False)
                second = fresh(t.case, keep=False)
                self.forgetful[t.case.key] = second.value or second.type

    def _find_inverse(self) -> None:
        name = self.fn.short
        if self.fn.owner or len(self.fn.params) != 1:
            return
        for a, b in PAIRS:
            if a not in name or (b in name and a in b):
                continue
            wanted = name.replace(a, b, 1)
            for o in self.others:
                if (
                    o.short == wanted
                    and not o.skip
                    and not o.owner
                    and len([p for p in o.params if p.default is None]) == 1
                ):
                    self.inverse = o
                    try:
                        self.back = Caller(self.project, o)
                    except Exception:
                        self.inverse = None
                    return


def _limits(fn: Function) -> list[Limit]:
    """Compare what the description says about a number with how the code compares it."""
    doc = " ".join(fn.doc.split(">>>")[0].split())
    said: dict[str, tuple[bool, str]] = {}
    for pattern, includes, upper in (
        (STRICT, False, False),
        (REACHES, True, False),
        (UNDER, False, True),
        (UP_TO, True, True),
    ):
        for m in pattern.finditer(doc):
            number = next(g for g in m.groups() if g)
            said.setdefault(f"{float(number)}:{upper}", (includes, m.group(0)))
    if not said:
        return []
    out = []
    try:
        tree = ast.parse(textwrap.dedent(fn.source))
    except SyntaxError:
        return []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Compare):
            continue
        sides = [node.left, *node.comparators]
        for a, op, b in zip(sides, node.ops, sides[1:], strict=False):
            flip = isinstance(a, ast.Constant)
            number, other = (a, b) if flip else (b, a)
            if (
                not isinstance(number, ast.Constant)
                or not isinstance(number.value, int | float)
                or isinstance(other, ast.Constant)
            ):
                continue
            above = isinstance(op, ast.Gt | ast.GtE) != flip
            if not isinstance(op, ast.Gt | ast.GtE | ast.Lt | ast.LtE):
                continue
            includes = isinstance(op, ast.GtE | ast.LtE)
            value = float(number.value)
            for upper in (False, True):
                found = said.get(f"{value}:{upper}")
                if found is None:
                    continue
                # `x < 50` is the other side of "50 or more", and `x > 50` is the other side of "up to 50".
                code_includes = includes if above != upper else not includes
                if code_includes != found[0]:
                    text = str(number.value)
                    out.append(Limit(text, found[1], found[0]))
    return out


def judge(w: Watch, case: Case, o: Outcome) -> list[Doubt]:
    if case.key in w._done:
        return w._done[case.key]
    out = list(_judge(w, case, o))
    out.sort(key=lambda d: -d.weight)
    w._done[case.key] = out
    return out


def _judge(w: Watch, case: Case, o: Outcome):  # type: ignore[no-untyped-def]
    fn = w.fn
    given = dict(case.args) | dict(case.make)
    numbers = [
        float(n)
        for v in given.values()
        if v[:1] not in "'\""
        for n in re.findall(r"(?<![\w'.])-?\d+(?:\.\d+)?", v)
    ]
    lengths = {float(len(v) - 2) for v in given.values() if v[:1] in "'\"" and "\\" not in v}

    promised = w.promised.get(case.key)
    if promised is not None and not _keeps(w, o, promised):
        yield Doubt(
            "promise",
            100,
            "The example in its description gives a different answer.",
            quote=promised,
            expected=promised,
        )

    if o.how == "stopped":
        if o.type == "TooLong":
            yield Doubt("endless", 96, "It ran for a very long time, so it may never finish.")
        return

    if o.how == "raised":
        documented = RAISES.findall(fn.doc)
        if not o.on_purpose:
            text = SURPRISES.get(o.type, f"It stops with {o.type}")
            if o.type in documented or o.type in fn.doc:
                return
            home = next((x for x in w.others if x.path == fn.path and x.line <= o.line <= x.end), None)
            if home and home.id != fn.id and not (fn.line <= o.line <= fn.end):
                yield Doubt("crash inside", 40, f"This comes from {home.short}, which it uses.")
                return
            sure = _expected_kind(fn, case)
            weight = 90 if o.type in SURPRISES else 62
            if o.type == "ValueError" and re.search(r"parse|read|load|from|convert|to_", fn.short):
                yield Doubt(
                    "refuses", 24, "It refuses text it cannot read. Check that this is the error you want."
                )
                return
            yield Doubt(
                "crash", weight if sure else weight - 42, f"{text}, and nothing in the code prepares for it."
            )
        elif documented and o.type not in documented:
            yield Doubt(
                "other error", 70, f"The description promises {documented[0]}, but this raises {o.type}."
            )
        return

    for limit in w.limits:
        if float(limit.number) in lengths or any(
            is_number(v) and float(v) == float(limit.number) for v in given.values()
        ):
            side = "includes" if limit.includes else "leaves out"
            opposite = "leaves it out" if limit.includes else "includes it"
            yield Doubt(
                "limit",
                94,
                f"The description {side} {limit.number} itself, but the code {opposite}.",
                quote=limit.quote,
            )
            break

    if case.key in w.forgetful:
        yield Doubt(
            "memory",
            92,
            f"A second call with the same input gives {_short(w.forgetful[case.key])}. It remembers something between calls.",
        )

    name = fn.short
    amount = (
        NEVER_NEGATIVE.search(name)
        or MONEY.search(name)
        or (MONEY_TALK.search(fn.doc.split(".")[0]) and o.type == "float")
    )
    if (
        o.value.startswith("-")
        and is_number(o.value)
        and amount
        and not re.search(r"change|diff|delta|balance|profit|net|adjust", name)
    ):
        if all(n >= 0 for n in numbers):
            yield Doubt(
                "negative", 88, f"A {_noun(name)} below zero is unusual, and every value going in was normal."
            )
        else:
            yield Doubt("negative input", 44, "It accepts a negative value without complaint.")
    elif numbers and min(numbers) < 0 and is_number(o.value):
        for n, v in given.items():
            if is_number(v) and float(v) < 0 and NEVER_NEGATIVE.search(n) and not fn.raises:
                yield Doubt("negative input", 42, f"It accepts a negative value for {n} without complaint.")
                break
    for n, v in given.items():
        if (
            re.search(r"percent|pct", n)
            and is_number(v)
            and float(v) > 100
            and not re.search(r"change|growth|tax|markup|grade", name)
        ):
            yield Doubt("percent", 60, f"It accepts more than 100 for {n}.")

    if o.value in ("float('nan')", "float('inf')", "float('-inf')"):
        yield Doubt("not a number", 84, "The answer is not a normal number.")
    if o.changed and not re.match(
        r"add|append|update|remove|insert|sort|apply|fill|push|pop|set|register|clear|merge_into|normali[sz]e_in",
        name,
    ):
        which = words(next(iter(o.changed)))
        yield Doubt(
            "changes input",
            78,
            f"It changes the {which} it was given, which can surprise the code that called it.",
        )
    yield from _promises(fn, given, o)
    if w.mixed and o.type == "NoneType" and not o.printed:
        yield Doubt("nothing", 74, f"It gives nothing back here, but a {_type(w.usual)} for other values.")
    hint = (fn.returns or "").strip("'\"")
    if (
        hint in ("int", "str", "bool", "float", "list", "dict")
        and o.type != hint
        and o.type != "NoneType"
        and not (hint == "float" and o.type in ("int", "bool"))
    ):
        yield Doubt(
            "other type", 72, f"The type hint promises a {_type(hint)}, but this is a {_type(o.type)}."
        )
    if hint in ("int", "str", "bool", "float", "list", "dict") and o.type == "NoneType" and not w.mixed:
        yield Doubt("nothing", 74, f"The type hint promises a {_type(hint)}, but this gives nothing back.")
    if (
        MONEY.search(name)
        and o.type == "float"
        and is_number(o.value)
        and "e" not in o.value
        and len(o.value.partition(".")[2]) > 2
        and not any(re.search(r"\.\d{3,}", v) for v in given.values())
    ):
        yield Doubt("cents", 58, "It is an amount of money with more than two decimals.")
    elif o.type == "float" and re.search(r"\.\d*(?:0{8,}|9{8,})\d*$", o.value):
        yield Doubt("rounding", 34, "The long decimals come from how computers store fractions.")
    if w.inverse and w.back and UNDOES.search(name) and o.exact and o.type != "NoneType":
        only = w.inverse.params[0].name
        there = next(iter(given.values()), "")
        back = w.back(Case(((only, o.value),)), keep=False)
        if back.how == "returned" and back.value != there:
            yield Doubt(
                "round trip",
                80,
                f"{w.inverse.short} should undo this, but it gives {_short(back.value)} back.",
            )
        elif back.how == "raised":
            yield Doubt("round trip", 80, f"{w.inverse.short} should undo this, but it fails on the result.")


def _promises(fn: Function, given: dict[str, str], o: Outcome):  # type: ignore[no-untyped-def]
    """Things a name or a description says about the shape of the result."""
    if not o.exact:
        return
    try:
        value = ast.literal_eval(o.value)
    except (ValueError, SyntaxError):
        return
    if isinstance(value, str | list):
        for p in fn.params:
            top = given.get(p.name, p.default or "")
            if (
                re.fullmatch(
                    r"(?:max_?)?(?:limit|length|len|width|size|chars|max)(?:_?(?:length|len|width|size|chars))?",
                    p.name,
                )
                and top.isdigit()
                and len(value) > int(top) > 0
            ):
                what = "letters" if isinstance(value, str) else "items"
                yield Doubt(
                    "too long", 86, f"The result has {len(value)} {what}, more than the {p.name} of {top}."
                )
    if (
        isinstance(value, str)
        and value != value.strip()
        and not re.search(r"pad|indent|center|just|prefix|raw|join", fn.short)
    ):
        spaced = any(v[1:-1] != v[1:-1].strip() for v in given.values() if v[:1] in "'\"")
        yield Doubt(
            "loose space",
            40 if spaced and value.strip() == "" else 64,
            "The result has a stray space at the start or the end.",
        )
    if (
        isinstance(value, list | tuple)
        and (promise := re.search(r"\b(?:adds? up to|sums? to)(?:\s+(?:the|its))?\s+(\w+)", fn.doc, re.I))
        and value
        and all(isinstance(x, int | float) for x in value)
    ):
        for n, v in given.items():
            if (
                is_number(v)
                and (promise[1].lower() in n.lower() or re.search(r"total|amount|sum|bill|price", n))
                and abs(sum(value) - float(v)) > (0.0051 if _whole_cents(float(v)) else 0.0101)
            ):
                yield Doubt(
                    "sum",
                    95,
                    f"The parts add up to {round(sum(value), 2)}, not {v}.",
                    quote=promise[0],
                    expected=_fair_parts(float(v), len(value)) if max(value) - min(value) < 0.011 else "",
                )


def _whole_cents(amount: float) -> bool:
    """49.995 cannot be split into whole cents, so 49.99 and 50.00 are both fair."""
    return abs(amount * 100 - round(amount * 100)) < 1e-6


def _fair_parts(total: float, parts: int) -> str:
    """The same split with the odd cents given to the first ones, so that it adds up."""
    cents, left = divmod(round(total * 100), parts)
    return repr([(cents + (i < left)) / 100 for i in range(parts)])


def _keeps(w: Watch, o: Outcome, promised: str) -> bool:
    if promised.startswith("raises "):
        return o.how == "raised" and o.type == promised.removeprefix("raises ").split(".")[-1]
    if o.how != "returned":
        return False
    if o.printed and o.type == "NoneType":
        return o.printed.strip() == promised.strip()
    try:
        value, mine = w.call.value(promised), w.call.value(o.value)
        return (bool(value == mine) and type(value) is type(mine)) or repr(mine) == promised
    except Exception:
        return o.value == promised


def _expected_kind(fn: Function, case: Case) -> bool:
    """A crash matters most when the value really was one the function says it takes."""
    kinds = {p.name: p.kind for p in (*fn.params, *fn.make)}
    return all(n in kinds and (kinds[n].sure or kinds[n].name != "any") for n, _ in (*case.args, *case.make))


def _noun(name: str) -> str:
    m = NEVER_NEGATIVE.search(name)
    return m.group(0) if m else "result"


def _type(name: str) -> str:
    return {
        "str": "text",
        "int": "whole number",
        "float": "number",
        "bool": "yes or no",
        "list": "list",
        "dict": "dictionary",
        "NoneType": "nothing",
    }.get(name, name)


def _short(text: str) -> str:
    return text if len(text) <= 60 else text[:57] + "..."


def documented_errors(fn: Function) -> list[str]:
    return RAISES.findall(fn.doc)
