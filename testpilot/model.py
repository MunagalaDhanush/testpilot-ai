"""The shapes that every part of TestPilot shares."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal


@dataclass(frozen=True)
class Kind:
    """What sort of value a parameter takes, such as a number or a list of dictionaries."""

    name: str
    inner: tuple[Kind, ...] = ()
    options: tuple[str, ...] = ()  # source text of the allowed values
    fields: tuple[tuple[str, Kind], ...] = ()  # for dictionaries and objects
    sure: bool = True  # False when it is a guess from how the code uses it


ANY = Kind("any", sure=False)


@dataclass(frozen=True)
class Param:
    name: str
    kind: Kind
    default: str | None = None
    keyword_only: bool = False
    position_only: bool = False
    near: tuple[str, ...] = ()  # numbers and words the code compares it with


@dataclass(frozen=True)
class Example:
    """A call and its result, written in a docstring."""

    call: str
    result: str


@dataclass
class Function:
    id: str  # "shop/pricing.py:discounted"
    path: str
    module: str
    name: str  # "discounted" or "Cart.total"
    owner: str | None
    params: list[Param]
    make: list[Param]  # what the class needs, for a method
    returns: str | None
    doc: str
    line: int
    end: int
    source: str
    complexity: int
    raises: list[str]
    calls: list[str]
    reaches: list[str]  # network, files, clock, chance, ...
    examples: list[Example]
    passes: list[tuple[str, str, int | str]] = field(default_factory=list)  # values handed to other functions
    is_async: bool = False
    is_generator: bool = False
    is_property: bool = False
    private: bool = False
    skip: str | None = None  # why it cannot be explored
    tip: str | None = None  # what would make it testable

    @property
    def short(self) -> str:
        return self.name.split(".")[-1]


@dataclass(frozen=True)
class Case:
    """One call. Values are kept as source text, so every call starts from fresh values."""

    args: tuple[tuple[str, str], ...]
    make: tuple[tuple[str, str], ...] = ()

    @property
    def key(self) -> str:
        text = ", ".join(f"{n}={v}" for n, v in self.args)
        return f"({', '.join(f'{n}={v}' for n, v in self.make)}) {text}" if self.make else text


@dataclass
class Outcome:
    how: Literal["returned", "raised", "stopped"]
    value: str = ""  # source text of the result, or its closest description
    exact: bool = True  # False when the value cannot be written as source
    type: str = ""
    message: str = ""
    on_purpose: bool = False  # the code itself says "raise"
    printed: str = ""
    changed: dict[str, str] = field(default_factory=dict)  # arguments the call changed
    after: dict[str, str] = field(default_factory=dict)  # attributes a method changed
    line: int = 0  # where an error came from
    lines: frozenset[int] = frozenset()
    path: frozenset[tuple[int, int]] = frozenset()
    steps: int = 0

    def same_as(self, other: Outcome) -> bool:
        """Would a caller see any difference?"""
        return (
            self.how == other.how
            and self.type == other.type
            and _close(self.value, other.value)
            and self.message == other.message
            and self.printed == other.printed
            and self.changed == other.changed
            and self.after == other.after
        )


def _close(a: str, b: str) -> bool:
    if a == b:
        return True
    try:
        x, y = float(a), float(b)
    except ValueError:
        return False
    return abs(x - y) <= 1e-9 * max(1.0, abs(x), abs(y))


@dataclass
class Trial:
    case: Case
    outcome: Outcome
    rank: int = 0  # how unusual the values are, 0 is the most ordinary call


@dataclass(frozen=True)
class Doubt:
    """A reason to ask a person about a result."""

    rule: str
    weight: int  # 0 to 100, higher is asked first
    why: str
    quote: str = ""  # words from the docstring that it goes against
    expected: str = ""  # what the words suggest, when that is known


@dataclass
class Finding:
    """One example worth keeping, and what a person said about it."""

    id: str
    function: str
    label: str
    case: Case
    call: str
    outcome: Outcome
    doubts: list[Doubt]
    answer: Literal["yes", "no", "skip"] | None = None
    expected: str = ""  # when the answer is no: a value, or "raises ValueError"

    @property
    def weight(self) -> int:
        return max((d.weight for d in self.doubts), default=0)
