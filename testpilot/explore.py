"""Try many inputs on a function, and keep the few that show something different."""

from __future__ import annotations

import ast
import hashlib
import textwrap
from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import islice, pairwise

from .clues import constants
from .doubts import Watch, judge
from .inputs import Supply, from_call, is_number
from .labels import call_text, label
from .model import Case, Finding, Function, Outcome, Trial
from .sandbox import Caller, LoadError, Project

BUDGET = 420  # calls for one function
KEEP = 14  # findings shown for one function


@dataclass
class Exploration:
    function: Function
    trials: list[Trial] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    lines: set[int] = field(default_factory=set)  # lines with code in them
    seen: set[int] = field(default_factory=set)  # lines that ran
    paths: int = 0
    problem: str | None = None  # why it could not be explored
    tip: str | None = None

    @property
    def coverage(self) -> float:
        return len(self.seen & self.lines) / len(self.lines) if self.lines else 1.0


Shape = tuple[str, str, frozenset[tuple[int, int]]]


def shape(o: Outcome) -> Shape:
    """Two calls with the same shape took the same way through the code."""
    return (o.how, o.type if o.how == "raised" else "", o.path)


def few_answers(trials: list[Trial]) -> bool:
    values = {t.outcome.value for t in trials if t.outcome.how == "returned"}
    return 1 < len(values) <= 6


def look(o: Outcome, by_value: bool) -> tuple[Shape, str]:
    """Like shape, but it also sees a choice made inside a single line."""
    return shape(o), o.value if by_value and o.how == "returned" else ""


def explore(
    project: Project, fn: Function, others: list[Function] | None = None, budget: int = BUDGET
) -> Exploration:
    out = Exploration(fn, lines=code_lines(fn))
    if fn.skip:
        out.problem, out.tip = fn.skip, fn.tip
        return out
    try:
        call = Caller(project, fn)
    except LoadError as e:
        out.problem = str(e)
        return out
    try:
        supply = Supply(fn, [*_constants_of(fn), *_named_limits(project, fn)])
    except RecursionError:
        out.problem = "Its inputs are too deeply nested to build."
        return out

    tried: dict[str, Trial] = {}
    shapes: dict[Shape, list[Trial]] = {}
    outside, limit = 0, budget

    def run(case: Case) -> bool:
        """True when the call showed a new way through the code."""
        nonlocal outside
        if case.key in tried or len(tried) >= limit:
            return False
        o = call(case)
        if o.how == "stopped" and not o.type:
            return False  # The value itself could not be built.
        if o.type in ("OutsideCode", "NotAllowed"):
            outside += 1
            out.problem = o.message
        t = tried[case.key] = Trial(case, o, supply.rank(case))
        out.seen |= o.lines & out.lines
        fresh = shape(o) not in shapes
        shapes.setdefault(shape(o), []).append(t)
        return fresh

    documented = [c for e in fn.examples if (c := from_call(fn, e.call))]
    for case in documented:
        run(case)
    stopped = 0
    for case in islice(supply.cases(), budget * 6):
        if len(tried) >= budget * 0.75:
            break
        fresh = run(case)
        last = tried.get(case.key)
        stopped += bool(last and last.outcome.type == "TooLong")
        if stopped > 6 or (outside >= 12 and outside == len(tried)):
            break
        if fresh:
            for near in islice(supply.near(case), 24):
                run(near)
    good = [t for t in tried.values() if t.outcome.type not in ("OutsideCode", "NotAllowed")]
    if not good:
        text = out.problem or "None of the values TestPilot tried fit this function."
        out.problem = text[0].upper() + text[1:] + ("" if text.endswith(".") else ".")
        out.tip = "Pass in what it needs, so it can run on its own."
        return out
    out.problem = None

    limit += 100  # finding exact limits may take a few more calls
    edges = _edges(good, run, supply, tried)
    out.trials = [t for t in tried.values() if t.outcome.type not in ("OutsideCode", "NotAllowed")]
    out.paths = len({shape(t.outcome) for t in out.trials})
    watch = Watch(project, fn, call, out.trials, others or [])
    chosen = _choose(supply, call, out.trials, documented, edges, watch)
    for case, outcome in chosen[: KEEP * 2]:
        text = call_text(fn, case)
        out.findings.append(
            Finding(
                finding_id(fn, case),
                fn.id,
                label(fn, case, outcome),
                case,
                text,
                outcome,
                judge(watch, case, outcome),
            )
        )
    out.findings.sort(key=lambda f: -f.weight)
    out.findings = _one_each(out.findings)
    odd = [f for f in out.findings if f.doubts][:KEEP]
    out.findings = odd + [f for f in out.findings if not f.doubts][: max(6, KEEP - len(odd) - 4)]
    _tell_apart(out.findings)
    return out


def _constants_of(fn: Function) -> list[str]:
    try:
        tree = ast.parse(textwrap.dedent(fn.source))
    except SyntaxError:
        return []
    body = tree.body[0]
    if isinstance(body, ast.FunctionDef | ast.AsyncFunctionDef) and ast.get_docstring(body):
        body.body = body.body[1:] or [ast.Pass()]
    return constants(body)[:24]


def _named_limits(project: Project, fn: Function) -> list[str]:
    """Numbers kept outside the function, such as LIMIT = 50 or SIZES = [10**3, 10**6]."""
    try:
        have = vars(project.load(fn.path))
        tree = ast.parse(textwrap.dedent(fn.source))
    except (LoadError, SyntaxError):
        return []
    out: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Name) or not isinstance(node.ctx, ast.Load):
            continue
        value = have.get(node.id)
        many = [*value, *value.values()] if isinstance(value, dict) else value
        if isinstance(many, list | tuple | set | frozenset) and len(many) <= 60:
            out += [repr(v) for v in many if type(v) in (int, float)]
        elif type(value) in (int, float):
            out.append(repr(value))
    return [v for v in dict.fromkeys(out) if v not in ("nan", "inf", "-inf")][:16]


def finding_id(fn: Function, case: Case) -> str:
    return hashlib.sha1(f"{fn.id}|{case.key}".encode()).hexdigest()[:10]


def code_lines(fn: Function) -> set[int]:
    """The lines Python can stop on, without the def line and the docstring."""
    try:
        node = ast.parse(textwrap.dedent(fn.source)).body[0]
    except (SyntaxError, IndexError):
        return set()
    if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
        return set()
    body = node.body[1:] if ast.get_docstring(node) else node.body
    found: set[int] = set()
    todo: list[ast.stmt] = list(body)
    while todo:
        s = todo.pop()
        if isinstance(s, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef | ast.Global | ast.Nonlocal):
            if not isinstance(s, ast.Global | ast.Nonlocal):
                found.add(s.lineno)
            continue
        if not isinstance(s, ast.Try | ast.Pass):
            found.add(s.lineno)
        for name in ("body", "orelse", "finalbody"):
            todo.extend(getattr(s, name, []))
        for h in getattr(s, "handlers", []):
            todo.extend(h.body)
        for c in getattr(s, "cases", []):
            todo.extend(c.body)
    return {n + fn.line - 1 for n in found}


def _edges(trials: list[Trial], run, supply: Supply, tried: dict[str, Trial]) -> list[Case]:  # type: ignore[no-untyped-def]
    """Neighbours that take different ways through the code, which is where off-by-one mistakes live."""
    names = [p.name for p in supply.fn.params]
    by_value = few_answers(trials)
    groups: dict[tuple[str, tuple[tuple[str, str], ...]], list[tuple[float, Trial]]] = {}
    for t in trials:
        given = dict(t.case.args)
        for n in names:
            if n in given and is_number(given[n]):
                rest = (*t.case.make, *((k, v) for k, v in t.case.args if k != n))
                groups.setdefault((n, rest), []).append((float(given[n]), t))
    pairs = []
    for key, row in groups.items():
        row.sort(key=lambda x: x[0])
        for (a, s), (b, t) in pairwise(row):
            if a != b and look(s.outcome, by_value) != look(t.outcome, by_value):
                pairs.append((s.rank + t.rank, key[0], a, b, s, t))
    pairs.sort(key=lambda p: p[0])
    out: list[Case] = []
    done: set[tuple[str, float, float]] = set()
    closed: set[tuple[str, float, float]] = set()
    for _, name, a, b, s, t in pairs:
        spot = (name, a, b)
        if spot in done or len(done) >= 8:
            continue
        done.add(spot)
        s, t = _close_in(name, s, t, run, tried, by_value)
        x, y = (float(dict(v.case.args)[name]) for v in (s, t))
        if (name, x, y) in closed:
            continue
        closed.add((name, x, y))
        if y - x <= max(1.0, abs(y) * 0.02):
            out += [s.case, t.case]
    return list(dict.fromkeys(out))[:10]


def _close_in(
    name: str, low: Trial, high: Trial, run: Callable[[Case], object], tried: dict[str, Trial], by_value: bool
) -> tuple[Trial, Trial]:
    """Halve the gap between two values until the exact limit is found."""
    values = [dict(x.case.args)[name] for x in (low, high)]
    whole = not any("." in v or "e" in v for v in values)
    for _ in range(12):
        a, b = (float(dict(x.case.args)[name]) for x in (low, high))
        if b - a <= (1 if whole else 0.011):
            break
        middle = (a + b) / 2
        text = str(int(middle)) if whole else repr(round(middle, 2))
        if float(text) in (a, b):
            break
        case = Case(tuple((k, text if k == name else v) for k, v in low.case.args), low.case.make)
        run(case)
        found = tried.get(case.key)
        if found is None or found.outcome.how == "stopped":
            break
        if look(found.outcome, by_value) == look(low.outcome, by_value):
            low = found
        else:
            high = found
    return low, high


def _choose(
    supply: Supply, call: Caller, trials: list[Trial], documented: list[Case], edges: list[Case], watch: Watch
) -> list[tuple[Case, Outcome]]:
    """The clearest call for each way through the code, plus the edges and anything odd."""
    by_shape: dict[Shape, list[Trial]] = {}
    for t in trials:
        by_shape.setdefault(shape(t.outcome), []).append(t)
    chosen: dict[str, tuple[Case, Outcome]] = {}
    known = {t.case.key: t.outcome for t in trials}

    def add(case: Case) -> None:
        if case.key not in chosen:
            chosen[case.key] = (case, known.get(case.key) or call(case))

    for case in documented:
        add(case)
    # Anything a person should look at, one for each kind of doubt.
    asked: set[str] = set()
    ranked = sorted(trials, key=lambda t: t.rank)
    for t in ranked:
        for d in judge(watch, t.case, t.outcome):
            tag = f"{d.rule}:{t.outcome.type}:{t.outcome.line}"
            if tag not in asked:
                asked.add(tag)
                add(t.case)
    # A function that only ever gives a few answers deserves an example of each.
    answers: dict[str, Trial] = {}
    for t in ranked:
        if t.outcome.how == "returned":
            answers.setdefault(t.outcome.value, t)
    if len(answers) <= 6:
        for t in answers.values():
            add(t.case)
    covered: set[int] = set()
    order = sorted(by_shape.values(), key=lambda ts: -len(ts[0].outcome.lines))
    for group in order:
        telling = [t for t in group if _telling(t)] or group
        best = min(telling, key=lambda t: t.rank)
        fresh = best.outcome.lines - covered
        if fresh or len(chosen) < KEEP:
            covered |= best.outcome.lines
            add(best.case)
    for case in edges:
        add(case)
    # A limit written inside a line, such as min(hours, 40), leaves no trace in the way taken. Show it anyway.
    for p in supply.fn.params:
        for n in [float(x) for x in p.near if is_number(x)][:3]:
            at = [
                (float(dict(t.case.args)[p.name]), t)
                for t in ranked
                if is_number(dict(t.case.args).get(p.name, ""))
            ]
            for low, high in ((n, n), (n + max(1, abs(n) * 0.05), float("inf"))):
                found = next((t for v, t in at if low <= v <= high and t.outcome.how == "returned"), None)
                if found and len(chosen) < KEEP:
                    add(found.case)
    # One example proves little, so simple functions get a few that differ.
    shown = {o.value for _, o in chosen.values()}
    for t in ranked:
        if len(chosen) >= 4:
            break
        if (
            t.outcome.how == "returned"
            and t.outcome.value not in shown
            and not judge(watch, t.case, t.outcome)
        ):
            shown.add(t.outcome.value)
            add(t.case)
    return list(chosen.values())


def _telling(t: Trial) -> bool:
    """An answer that is the same as the input, or empty, says little."""
    o = t.outcome
    if o.how != "returned":
        return True
    return o.value not in ("0", "0.0", "None", "''", "[]", "{}") and o.value not in [
        v for _, v in t.case.args
    ]


def _tell_apart(findings: list[Finding]) -> None:
    """No two examples of one function may have the same label."""
    for again in (False, True):
        used: dict[str, int] = {}
        for f in findings:
            used[f.label] = used.get(f.label, 0) + 1
        count: dict[str, int] = {}
        for f in findings:
            if used[f.label] < 2:
                continue
            count[f.label] = count.get(f.label, 0) + 1
            values = ", ".join(v for _, v in (*f.case.make, *f.case.args))
            if not again and len(values) <= 36:
                f.label = f"values {values}"
            elif again and count[f.label] > 1:
                f.label = f"{f.label}, case {count[f.label]}"


def _one_each(findings: list[Finding]) -> list[Finding]:
    """Asking the same thing about three inputs wastes a person's time, so keep the clearest."""
    out: list[Finding] = []
    asked: set[tuple[object, ...]] = set()
    refused: dict[tuple[str, int], int] = {}
    for f in findings:
        if f.outcome.how == "raised" and not f.doubts:
            spot = (f.outcome.type, f.outcome.line)
            refused[spot] = refused.get(spot, 0) + 1
            if refused[spot] > 2:
                continue
        if f.doubts:
            d = f.doubts[0]
            tag = (d.rule, f.outcome.type if f.outcome.how == "raised" else "", f.outcome.line, d.quote)
            if tag in asked:
                continue
            asked.add(tag)
        out.append(f)
    return out
