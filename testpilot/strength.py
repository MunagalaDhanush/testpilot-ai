"""Plant small bugs in the code, one at a time, and see whether the tests notice."""

from __future__ import annotations

import ast
import copy
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any

from .doubts import Watch, judge
from .explore import Exploration, finding_id
from .labels import call_text, label
from .model import Finding, Function
from .sandbox import Caller, LoadError, Project

MOST = 40  # planted bugs in one function


@dataclass
class Plant:
    """One planted bug."""

    id: str
    function: str
    line: int
    before: str
    after: str
    what: str
    state: str = "missed"  # caught, missed, or harmless
    by: str = ""  # the example that caught it
    cure: Finding | None = None  # an example that would catch it


@dataclass
class Strength:
    function: str
    plants: list[Plant] = field(default_factory=list)

    @property
    def caught(self) -> int:
        return sum(p.state == "caught" for p in self.plants)

    @property
    def missed(self) -> int:
        return sum(p.state == "missed" for p in self.plants)

    @property
    def harmless(self) -> int:
        return sum(p.state == "harmless" for p in self.plants)


COMPARE: dict[type[ast.cmpop], list[tuple[type[ast.cmpop], str]]] = {
    ast.Lt: [(ast.LtE, "includes the limit itself"), (ast.GtE, "turns the comparison around")],
    ast.LtE: [(ast.Lt, "leaves out the limit itself"), (ast.Gt, "turns the comparison around")],
    ast.Gt: [(ast.GtE, "includes the limit itself"), (ast.LtE, "turns the comparison around")],
    ast.GtE: [(ast.Gt, "leaves out the limit itself"), (ast.Lt, "turns the comparison around")],
    ast.Eq: [(ast.NotEq, "turns equal into not equal")],
    ast.NotEq: [(ast.Eq, "turns not equal into equal")],
    ast.In: [(ast.NotIn, "turns in into not in")],
    ast.NotIn: [(ast.In, "turns not in into in")],
    ast.Is: [(ast.IsNot, "turns is into is not")],
    ast.IsNot: [(ast.Is, "turns is not into is")],
}
MATH: dict[type[ast.operator], tuple[type[ast.operator], str]] = {
    ast.Add: (ast.Sub, "subtracts instead of adding"),
    ast.Sub: (ast.Add, "adds instead of subtracting"),
    ast.Mult: (ast.Div, "divides instead of multiplying"),
    ast.Div: (ast.Mult, "multiplies instead of dividing"),
    ast.FloorDiv: (ast.Div, "keeps the part after the point"),
    ast.Mod: (ast.Mult, "multiplies instead of taking the rest"),
    ast.Pow: (ast.Mult, "multiplies instead of raising to a power"),
}


Change = Callable[[Any], None]


def _changes(node: ast.AST) -> Iterator[tuple[Change | None, str]]:
    """Ways to break one piece of code. Each is applied to a copy."""
    if isinstance(node, ast.Compare):
        for i, op in enumerate(node.ops):
            for other, what in COMPARE.get(type(op), []):
                yield _swap(i, other), what
    elif isinstance(node, ast.BinOp | ast.AugAssign) and type(node.op) in MATH:
        if isinstance(node, ast.BinOp) and any(
            isinstance(s, ast.JoinedStr) or (isinstance(s, ast.Constant) and isinstance(s.value, str))
            for s in (node.left, node.right)
        ):
            return
        sign, what = MATH[type(node.op)]
        yield (lambda n: setattr(n, "op", sign())), what
    elif isinstance(node, ast.BoolOp):
        both = isinstance(node.op, ast.And)
        yield (
            (lambda n: setattr(n, "op", ast.Or() if both else ast.And())),
            "needs only one condition" if both else "needs every condition",
        )
    elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        yield _drop_not, "drops the word not"
    elif isinstance(node, ast.Constant):
        v = node.value
        if isinstance(v, bool):
            yield (lambda n: setattr(n, "value", not v)), f"uses {not v} instead of {v}"
        elif isinstance(v, int | float):
            yield (lambda n: setattr(n, "value", v + 1)), f"uses {v + 1} instead of {v}"
        elif isinstance(v, str) and v:
            yield (lambda n: setattr(n, "value", "")), "uses an empty text"
    elif (
        isinstance(node, ast.Return)
        and node.value
        and not (isinstance(node.value, ast.Constant) and node.value.value is None)
    ):
        yield (lambda n: setattr(n, "value", ast.Constant(None))), "returns nothing"
    elif isinstance(node, ast.Break):
        yield None, "does not stop the loop early"
    elif isinstance(node, ast.Raise | ast.Expr | ast.AugAssign | ast.Continue):
        yield (
            None,
            {"Raise": "lets the bad value through", "Continue": "does not skip the item"}.get(
                type(node).__name__, "leaves out this step"
            ),
        )


def _swap(i: int, other: type[ast.cmpop]) -> Change:
    return lambda n: n.ops.__setitem__(i, other())


def _drop_not(n: ast.AST) -> None:
    n.op, n.operand = ast.Not(), ast.UnaryOp(ast.Not(), n.operand)  # type: ignore[attr-defined]


def plants(project: Project, fn: Function) -> list[tuple[Plant, ast.Module]]:
    """Every small bug that fits in this function, as changed copies of its file."""
    tree = ast.parse(project.files[fn.path])
    home = _find(tree, fn)
    if home is None:
        return []
    skip = (
        {id(home.body[0].value)} if ast.get_docstring(home) and isinstance(home.body[0], ast.Expr) else set()
    )
    # Do not touch defaults, type hints, or the words of an error message.
    for x in ast.walk(home):
        if isinstance(x, ast.Raise | ast.FormattedValue | ast.JoinedStr | ast.arguments | ast.Subscript):
            inside = (
                [x.slice]
                if isinstance(x, ast.Subscript) and isinstance(x.slice, ast.Constant)
                else []
                if isinstance(x, ast.Subscript)
                else list(ast.walk(x))[1:]
            )
            skip |= {id(y) for y in inside if isinstance(y, ast.Constant)}
    if home.returns:
        skip |= {id(y) for y in ast.walk(home.returns)}
    spots = [(i, n) for i, n in enumerate(ast.walk(tree)) if _inside(home, n) and id(n) not in skip]
    found: list[tuple[Plant, ast.Module]] = []
    for index, node in spots:
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            continue
        for change, what in _changes(node):
            broken = copy.deepcopy(tree)
            target = next(n for i, n in enumerate(ast.walk(broken)) if i == index)
            if change is None:
                if not _remove(broken, target):
                    continue
            else:
                change(target)
            ast.fix_missing_locations(broken)
            line = getattr(node, "lineno", fn.line)
            old, new = _line(tree, node), _line(broken, target) if change is not None else "(removed)"
            if old == new:
                continue
            found.append((Plant(f"{fn.id}#{len(found)}", fn.id, line, old, new, what), broken))
    if len(found) > MOST:  # Spread them evenly instead of testing only the first lines.
        step = len(found) / MOST
        found = [found[int(i * step)] for i in range(MOST)]
    return found


def _find(tree: ast.Module, fn: Function) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
    body: list[ast.stmt] = tree.body
    if fn.owner:
        body = next((n.body for n in body if isinstance(n, ast.ClassDef) and n.name == fn.owner), [])
    for n in body:
        if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef) and n.name == fn.short:
            return n
    return None


def _inside(home: ast.AST, node: ast.AST) -> bool:
    cache = home.__dict__.setdefault(
        "_testpilot", {id(n) for s in getattr(home, "body", []) for n in ast.walk(s)}
    )
    return id(node) in cache


def _remove(tree: ast.AST, target: ast.AST) -> bool:
    for n in ast.walk(tree):
        for name in ("body", "orelse", "finalbody"):
            block = getattr(n, name, None)
            if isinstance(block, list) and target in block:
                block[block.index(target)] = ast.copy_location(ast.Pass(), target)
                return True
    return False


def _line(tree: ast.AST, node: ast.AST) -> str:
    """The statement around a piece of code, on one line."""
    best: ast.AST = node
    for n in ast.walk(tree):
        if isinstance(n, ast.stmt) and any(x is node for x in ast.walk(n)):
            best = n
    if isinstance(best, ast.If | ast.While):
        return f"{'if' if isinstance(best, ast.If) else 'while'} {ast.unparse(best.test)}:"
    if isinstance(best, ast.For):
        return f"for {ast.unparse(best.target)} in {ast.unparse(best.iter)}:"
    return ast.unparse(best).split("\n")[0]


def measure(
    project: Project, e: Exploration, others: list[Function], findings: list[Finding] | None = None
) -> Strength:
    """Run the examples against every planted bug."""
    fn = e.function
    out = Strength(fn.id)
    if e.problem:
        return out
    examples = [
        f
        for f in (e.findings if findings is None else findings)
        if f.answer != "no" and f.outcome.how != "stopped"
    ]
    slowest = max((t.outcome.steps for t in e.trials), default=0)
    steps = slowest * 8 + 400
    watch: Watch | None = None
    for plant, tree in plants(project, fn):
        copy_ = Project(project.files)
        try:
            copy_.replace(fn.path, compile(tree, f"<{fn.path}>", "exec"))
            call = Caller(copy_, fn, steps)
        except (LoadError, SyntaxError, ValueError):
            plant.state, plant.by = "caught", "The file no longer loads"
            out.plants.append(plant)
            continue
        hit = next((f for f in examples if not call(f.case, keep=False).same_as(f.outcome)), None)
        if hit:
            plant.state, plant.by = "caught", hit.id
        else:
            # Is there any input that shows the difference? If so, offer it as a new example.
            other = next(
                (
                    t
                    for t in sorted(e.trials, key=lambda t: t.rank)
                    if t.outcome.how != "stopped" and not call(t.case, keep=False).same_as(t.outcome)
                ),
                None,
            )
            if other is None:
                plant.state = "harmless"
            else:
                if watch is None:
                    watch = Watch(project, fn, Caller(project, fn), e.trials, others)
                case = other.case
                plant.cure = Finding(
                    finding_id(fn, case),
                    fn.id,
                    label(fn, case, other.outcome),
                    case,
                    call_text(fn, case),
                    other.outcome,
                    judge(watch, case, other.outcome),
                )
        out.plants.append(plant)
    return out
