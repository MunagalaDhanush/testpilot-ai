"""Work out what a parameter holds, from its type hint, its default, its name, and how it is used."""

from __future__ import annotations

import ast
import re
from collections import defaultdict
from typing import TYPE_CHECKING

from .model import ANY, Kind

if TYPE_CHECKING:
    from .reader import ClassInfo

Path = tuple[str, ...]  # ("items", "[]", "price") is items[...]["price"]
EACH = "[]"
TEXT_METHODS = {
    "split",
    "strip",
    "lower",
    "upper",
    "startswith",
    "endswith",
    "replace",
    "title",
    "encode",
    "isdigit",
    "isalpha",
    "isalnum",
    "splitlines",
    "lstrip",
    "rstrip",
    "partition",
    "casefold",
    "capitalize",
    "removeprefix",
    "removesuffix",
    "rsplit",
    "zfill",
    "isupper",
    "islower",
    "isspace",
}
SIMPLE = {
    "int": "int",
    "float": "float",
    "complex": "float",
    "str": "str",
    "bool": "bool",
    "bytes": "bytes",
    "list": "list",
    "List": "list",
    "Sequence": "list",
    "Iterable": "list",
    "Collection": "list",
    "MutableSequence": "list",
    "Iterator": "iterator",
    "Generator": "iterator",
    "dict": "dict",
    "Dict": "dict",
    "Mapping": "dict",
    "MutableMapping": "dict",
    "defaultdict": "dict",
    "set": "set",
    "Set": "set",
    "frozenset": "set",
    "FrozenSet": "set",
    "AbstractSet": "set",
    "tuple": "tuple",
    "Tuple": "tuple",
    "None": "none",
    "date": "date",
    "datetime": "datetime",
    "timedelta": "timedelta",
    "time": "time",
    "Decimal": "Decimal",
    "Fraction": "Fraction",
    "Number": "float",
    "Real": "float",
    "Callable": "callable",
    "Any": "any",
    "object": "any",
}
# Names that say what is inside. The first match wins.
NAMES: list[tuple[str, str]] = [
    (
        r"^(is|has|can|should|use|allow|include|with)_|^(flag|strict|reverse|verbose|enabled|active|member|express)$",
        "bool",
    ),
    (r"email|e_mail", "email"),
    (r"url|link|href", "url"),
    (r"percent|pct", "percent"),
    (
        r"price|amount|total|cost|balance|salary|income|fee|money|subtotal|spend|revenue|budget|sales|expense|claim|wage",
        "money",
    ),
    (r"rate|ratio|weight|height|width|distance|temperature|score|speed|factor", "float"),
    (
        r"count|qty|quantity|num|age|year|month|day|hour|minute|second|size|length|limit|index|nights|guests|seats|stock|points|^n$|^k$|^i$|^j$|page",
        "int",
    ),
    (r"names$|words$|tags$|lines$|strings$", "texts"),
    (r"numbers|values|scores|prices|amounts|nums|arr|array|data$|sizes|ages|grades", "numbers"),
    (
        r"name|text|word|title|string|message|phrase|sentence|code|sku|slug|label|line|token|key|char|password|phone|country|city|region|status|currency|^s$|^t$",
        "str",
    ),
    (r"items|rows|records|orders|entries|list|elements|users|products", "list"),
]


# Realistic words for common names, so that examples read well.
SAYINGS: list[tuple[str, tuple[str, ...]]] = [
    (r"first|given", ("'Ana'", "'Li'")),
    (r"last|surname|family", ("'Silva'", "'Chen'")),
    (r"^(?:user_?name|login|nick\w*)$", ("'ana_silva'", "'li'")),
    (r"^(?:full_?)?name$|customer|author|person|guest", ("'Ana Silva'", "'Li'")),
    (r"product|item", ("'Green Tea'", "'mug'")),
    (r"title|heading|subject", ("'A Short Title'", "'news'")),
    (r"city|town", ("'Lisbon'", "'New York'")),
    (r"country", ("'Portugal'", "'PT'")),
    (r"tag|label|category", ("'new'", "'on sale'")),
    (r"sku|code|coupon|voucher|token|key", ("'A-100'", "'b200'")),
    (r"phone", ("'+1 555 010 0199'", "'5550100'")),
    (r"password|secret", ("'apple'", "'Green Apple'")),
    (r"message|text|sentence|phrase|body|comment", ("'Tea is ready'", "'hi'")),
]


def _text(name: str) -> Kind:
    low = re.sub(r"(?<=[a-z])(?=[A-Z])", "_", name).lower()
    for pattern, words in SAYINGS:
        if re.search(pattern, low):
            return Kind("str", options=words, sure=False)
    return Kind("str", sure=False)


def from_name(name: str) -> Kind | None:
    low = re.sub(r"(?<=[a-z])(?=[A-Z])", "_", name).lower()
    for pattern, kind in NAMES:
        if re.search(pattern, low):
            if kind == "texts":
                return Kind("list", (Kind("str", sure=False),), sure=False)
            if kind == "numbers":
                return Kind("list", (Kind("int", sure=False),), sure=False)
            return _text(name) if kind == "str" else Kind(kind, sure=False)
    return None


def constants(node: ast.AST) -> list[str]:
    """Every number and short text in the code, as source."""
    out = []
    for x in ast.walk(node):
        if isinstance(x, ast.Constant) and isinstance(x.value, int | float | str):
            if isinstance(x.value, bool) or (isinstance(x.value, str) and len(x.value) > 24):
                continue
            out.append(repr(x.value))
        elif (
            isinstance(x, ast.UnaryOp) and isinstance(x.op, ast.USub) and isinstance(x.operand, ast.Constant)
        ):
            out.append(ast.unparse(x))
    return list(dict.fromkeys(out))


class Clues(ast.NodeVisitor):
    """Follows parameters through a function and notes how each part of them is used."""

    def __init__(self) -> None:
        self.env: dict[str, Path] = {}
        self.uses: dict[Path, set[str]] = defaultdict(set)
        self.near: dict[Path, list[str]] = defaultdict(list)
        self.tables: dict[str, list[str]] = {}  # dictionaries at the top of the file, and their keys
        self.passes: list[tuple[str, str, int | str]] = []  # parameter, function, position or name

    @classmethod
    def of(
        cls, node: ast.FunctionDef | ast.AsyncFunctionDef, tables: dict[str, list[str]] | None = None
    ) -> Clues:
        self = cls()
        self.tables = tables or {}
        for a in [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs]:
            self.env[a.arg] = (a.arg,)
        for s in node.body:
            self.visit(s)
        return self

    def at(self, node: ast.AST) -> Path | None:
        if isinstance(node, ast.Name):
            return self.env.get(node.id)
        if isinstance(node, ast.Subscript):
            base = self.at(node.value)
            if base is None:
                return None
            if isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, str):
                self.uses[base].add("dict")
                return (*base, node.slice.value)
            self.uses[base].add("indexed")
            return base if isinstance(node.slice, ast.Slice) else (*base, EACH)
        if isinstance(node, ast.Attribute):
            base = self.at(node.value)
            return (*base, "." + node.attr) if base else None
        if isinstance(node, ast.Call):
            name = node.func.id if isinstance(node.func, ast.Name) else ""
            if name in ("sorted", "list", "reversed", "tuple", "set", "abs", "round", "float") and node.args:
                return self.at(node.args[0])
            if isinstance(node.func, ast.Attribute):
                base = self.at(node.func.value)
                if base and node.func.attr == "get" and node.args and isinstance(node.args[0], ast.Constant):
                    self.uses[base].add("dict")
                    return (*base, str(node.args[0].value))
                if base and node.func.attr in ("strip", "lower", "upper", "casefold", "replace", "title"):
                    return base
        return None

    def bind(self, target: ast.expr, value: Path | None) -> None:
        if isinstance(target, ast.Name):
            if value:
                self.env[target.id] = value
            else:
                self.env.pop(target.id, None)
        elif isinstance(target, ast.Tuple | ast.List) and value:
            for i, t in enumerate(target.elts):
                self.uses[value].add(f"pair{len(target.elts)}")
                self.bind(t, (*value, f"#{i}"))

    def loop(self, target: ast.expr, over: ast.expr) -> None:
        if isinstance(over, ast.Call):
            name = over.func.id if isinstance(over.func, ast.Name) else ""
            if name == "enumerate" and over.args and isinstance(target, ast.Tuple) and len(target.elts) == 2:
                self.loop(target.elts[1], over.args[0])
                return
            if name == "zip" and isinstance(target, ast.Tuple) and len(target.elts) == len(over.args):
                for t, a in zip(target.elts, over.args, strict=True):
                    self.loop(t, a)
                return
            if isinstance(over.func, ast.Attribute) and over.func.attr in ("items", "values", "keys"):
                base = self.at(over.func.value)
                if base:
                    self.uses[base].add("dict")
                    if over.func.attr == "items" and isinstance(target, ast.Tuple) and len(target.elts) == 2:
                        self.bind(target.elts[0], (*base, "key"))
                        self.bind(target.elts[1], (*base, "value"))
                    else:
                        self.bind(target, (*base, over.func.attr.removesuffix("s")))
                return
        base = self.at(over)
        if base:
            self.uses[base].add("looped")
            self.bind(target, (*base, EACH))

    def visit_For(self, node: ast.For) -> None:
        self.visit(node.iter)
        self.loop(node.target, node.iter)
        for s in [*node.body, *node.orelse]:
            self.visit(s)

    def _comprehension(self, node: ast.ListComp | ast.SetComp | ast.GeneratorExp | ast.DictComp) -> None:
        kept = dict(self.env)
        for g in node.generators:
            self.visit(g.iter)
            self.loop(g.target, g.iter)
            for i in g.ifs:
                self.visit(i)
        for part in [node.key, node.value] if isinstance(node, ast.DictComp) else [node.elt]:
            if part is not None:
                self.visit(part)
        self.env = kept

    visit_ListComp = visit_SetComp = visit_GeneratorExp = visit_DictComp = _comprehension

    def visit_Assign(self, node: ast.Assign) -> None:
        self.visit(node.value)
        for t in node.targets:
            if (
                isinstance(t, ast.Name)
                and t.id in self.env
                and self.at(node.value) is None
                and self.env[t.id] == (t.id,)
            ):
                continue  # A parameter that is overwritten with something worked out from it.
            self.bind(t, self.at(node.value))

    def visit_Compare(self, node: ast.Compare) -> None:
        sides = [node.left, *node.comparators]
        for a, op, b in zip(sides, node.ops, sides[1:], strict=False):
            for x, y in ((a, b), (b, a)):
                if isinstance(x, ast.Call) and isinstance(x.func, ast.Name) and x.func.id == "len" and x.args:
                    inside = self.at(x.args[0])
                    if inside and isinstance(y, ast.Constant) and isinstance(y.value, int):
                        self.near[inside].append(f"len:{y.value}")
                    continue
                if (
                    isinstance(op, ast.In | ast.NotIn)
                    and x is a
                    and isinstance(y, ast.Name)
                    and y.id in self.tables
                ):
                    self._key(x, y.id)
                where = self.at(x)
                if where is None:
                    continue
                if isinstance(op, ast.In | ast.NotIn):
                    if x is b:
                        self.uses[where].add("holds")
                        if isinstance(y, ast.Constant) and isinstance(y.value, str):
                            self.uses[where].add("holds text")
                            self.near[where].append(repr(y.value))
                    elif isinstance(y, ast.Tuple | ast.List | ast.Set):
                        self.near[where] += constants(y)
                        self.uses[where] |= {"text" if c[0] in "'\"" else "number" for c in constants(y)}
                    continue
                value = constants(y) if isinstance(y, ast.Constant | ast.UnaryOp) else []
                for c in value:
                    self.near[where].append(c)
                    self.uses[where].add("text" if c[0] in "'\"" else "fraction" if "." in c else "number")
                if isinstance(op, ast.Lt | ast.LtE | ast.Gt | ast.GtE) and not value:
                    self.uses[where].add("ordered")
        self.generic_visit(node)

    def visit_Subscript(self, node: ast.Subscript) -> None:
        if isinstance(node.value, ast.Name) and node.value.id in self.tables:
            self._key(node.slice, node.value.id)
        self.at(node)
        self.generic_visit(node)

    def _key(self, key: ast.expr, table: str) -> None:
        where = self.at(key)
        if where:
            keys = self.tables[table]
            self.near[where] += keys
            self.uses[where] |= {"text" if k[0] in "'\"" else "number" for k in keys}

    def visit_BinOp(self, node: ast.BinOp) -> None:
        text = any(
            isinstance(s, ast.JoinedStr) or (isinstance(s, ast.Constant) and isinstance(s.value, str))
            for s in (node.left, node.right)
        )
        for side in (node.left, node.right):
            where = self.at(side)
            if where:
                if text:
                    if side is not node.left or not isinstance(node.op, ast.Mult | ast.Mod):
                        self.uses[where].add("text" if isinstance(node.op, ast.Add) else "shown")
                elif isinstance(node.op, ast.Add):
                    self.uses[where].add("added")
                else:
                    self.uses[where].add("number")
        if isinstance(node.op, ast.Sub):
            self._edge([node.left, node.right])
        self.generic_visit(node)

    def _edge(self, sides: list[ast.expr]) -> None:
        """`min(hours, 40)` and `hours - 40` hold a limit just like `hours > 40` does."""
        numbers = [c for s in sides if isinstance(s, ast.Constant) for c in constants(s) if c[0] not in "'\""]
        for s in sides:
            where = self.at(s)
            if where and numbers:
                self.near[where] += [
                    n for n in numbers if n not in self.near[where] and float(n) not in (0, 1)
                ]

    def visit_AugAssign(self, node: ast.AugAssign) -> None:
        where = self.at(node.value)
        if where:
            self.uses[where].add("added" if isinstance(node.op, ast.Add) else "number")
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        self._note_passing(node)
        if isinstance(node.func, ast.Attribute) and node.func.attr == "get" and node.args:
            table = node.func.value
            if isinstance(table, ast.Name) and table.id in self.tables:
                self._key(node.args[0], table.id)
        if isinstance(node.func, ast.Attribute):
            base = self.at(node.func.value)
            if base:
                method = node.func.attr
                if method in TEXT_METHODS:
                    self.uses[base].add("text")
                elif method in ("append", "extend", "insert", "sort", "pop", "index", "remove"):
                    self.uses[base].add("list")
                elif method in ("items", "values", "keys", "setdefault", "update", "get"):
                    self.uses[base].add("dict")
                    self.at(node)
                elif method in ("isoformat", "strftime", "weekday", "isoweekday"):
                    self.uses[base].add("date")
        elif isinstance(node.func, ast.Name) and node.args:
            name = node.func.id
            if name in ("min", "max") and len(node.args) > 1:
                self._edge(node.args)
            for a in node.args:
                where = self.at(a)
                if where is None:
                    continue
                if name in ("sum", "mean", "median"):
                    self.uses[where].add("looped")
                    self.uses[(*where, EACH)].add("number")
                elif (name in ("max", "min") and len(node.args) == 1) or name in (
                    "sorted",
                    "set",
                    "list",
                    "len",
                ):
                    self.uses[where].add("sized" if name == "len" else "looped")
                elif name in ("range", "round", "abs", "max", "min", "divmod", "pow"):
                    self.uses[where].add("whole" if name == "range" else "number")
        if (
            isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "re"
        ):
            for a in node.args[1:]:
                where = self.at(a)
                if where:
                    self.uses[where].add("text")
        self.generic_visit(node)

    def _note_passing(self, node: ast.Call) -> None:
        name = (
            node.func.id
            if isinstance(node.func, ast.Name)
            else node.func.attr
            if isinstance(node.func, ast.Attribute)
            else ""
        )
        spots: list[tuple[int | str, ast.expr]] = [
            *enumerate(node.args),
            *((k.arg, k.value) for k in node.keywords if k.arg),
        ]
        for spot, value in spots:
            where = self.at(value)
            if where and len(where) == 1 and name:
                self.passes.append((where[0], name, spot))

    def kind(self, where: Path, name: str) -> Kind | None:
        """What the uses add up to. None when there is nothing to go on."""
        uses = self.uses.get(where, set())
        parts = {
            p[len(where)]
            for p in [*self.uses, *self.near]
            if len(p) > len(where) and p[: len(where)] == where
        }
        by_name = from_name(name)
        attributes = sorted(p[1:] for p in parts if p.startswith("."))
        if attributes and not uses & {"text", "list", "dict", "number", "looped"}:
            dates = {"year", "month", "day", "days", "hour"}
            if set(attributes) <= dates or "date" in uses:
                return Kind("timedelta" if "days" in attributes else "date", sure=False)
            return Kind(
                "record",
                fields=tuple(
                    (a, self.kind((*where, "." + a), a) or from_name(a) or Kind("int", sure=False))
                    for a in attributes
                ),
                sure=False,
            )
        if "date" in uses:
            return Kind("date", sure=False)
        keys = sorted(p for p in parts if p not in (EACH, "key", "value") and p[0] not in ".#")
        if keys:
            return Kind(
                "dict",
                fields=tuple(
                    (k, self.kind((*where, k), k) or from_name(k) or Kind("int", sure=False)) for k in keys
                ),
                sure=False,
            )
        if "dict" in uses:
            inner = self.kind((*where, "value"), "value") or Kind("int", sure=False)
            return Kind("dict", (Kind("str", sure=False), inner), sure=False)
        if "text" in uses or "holds text" in uses:
            return by_name if by_name and by_name.name in ("email", "url") else _text(name)
        pair = next((u for u in uses if u.startswith("pair")), None)
        if pair:
            size = int(pair[4:])
            return Kind(
                "tuple",
                tuple(self.kind((*where, f"#{i}"), "") or Kind("int", sure=False) for i in range(size)),
                sure=False,
            )
        if uses & {"looped", "list", "indexed", "holds"} or (uses == {"sized"} and not by_name):
            if by_name and by_name.name == "str":
                return by_name
            single = name[:-1] if name.endswith("s") else ""
            item = self.kind((*where, EACH), single) or (
                by_name.inner[0] if by_name and by_name.inner else None
            )
            return Kind("list", (item or from_name(single) or Kind("int", sure=False),), sure=False)
        if uses & {"number", "fraction", "whole", "ordered", "added"}:
            if by_name and by_name.name in ("money", "percent", "float", "int"):
                return by_name
            return Kind("float" if "fraction" in uses else "int", sure=False)
        return by_name


def kind_from_annotation(node: ast.expr | None, classes: dict[str, ClassInfo]) -> Kind:
    if node is None:
        return ANY
    if isinstance(node, ast.Constant):
        if node.value is None:
            return Kind("none")
        if isinstance(node.value, str):
            try:
                return kind_from_annotation(ast.parse(node.value, mode="eval").body, classes)
            except SyntaxError:
                return ANY
        return ANY
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        return Kind(
            "union", (kind_from_annotation(node.left, classes), kind_from_annotation(node.right, classes))
        )
    if isinstance(node, ast.Name | ast.Attribute):
        name = node.id if isinstance(node, ast.Name) else node.attr
        if name in classes:
            info = classes[name]
            if info.enum:
                return Kind("choice", options=tuple(info.enum))
            if info.plain:
                return Kind(
                    "object",
                    options=(name,),
                    fields=tuple((p.name, p.kind) for p in info.params if p.default is None),
                )
            return ANY
        return Kind(SIMPLE[name]) if name in SIMPLE else ANY
    if isinstance(node, ast.Subscript):
        name = node.value.id if isinstance(node.value, ast.Name) else getattr(node.value, "attr", "")
        parts = list(node.slice.elts) if isinstance(node.slice, ast.Tuple) else [node.slice]
        if name == "Literal":
            return Kind("choice", options=tuple(ast.unparse(p) for p in parts))
        if name == "Optional":
            return Kind("union", (kind_from_annotation(parts[0], classes), Kind("none")))
        if name == "Union":
            return Kind("union", tuple(kind_from_annotation(p, classes) for p in parts))
        if name in ("Annotated", "Final"):
            return kind_from_annotation(parts[0], classes)
        base = SIMPLE.get(name, "any")
        if (
            base == "tuple"
            and len(parts) == 2
            and isinstance(parts[1], ast.Constant)
            and parts[1].value is ...
        ):
            return Kind("tuples", (kind_from_annotation(parts[0], classes),))
        return Kind(base, tuple(kind_from_annotation(p, classes) for p in parts))
    return ANY


def _narrow(hint: Kind, used: Kind | None) -> Kind:
    """A bare `list` or `dict` says little, so fill in what the code shows about the inside."""
    if used is None:
        return hint
    if (
        hint.name == "dict"
        and used.name == "dict"
        and used.fields
        and (not hint.inner or hint.inner[-1].name in ("any", "union"))
    ):
        return Kind("dict", hint.inner, fields=used.fields)
    if hint.name == "list" and used.name == "list" and used.inner:
        inner = _narrow(hint.inner[0], used.inner[0]) if hint.inner else used.inner[0]
        return Kind("list", (inner,))
    if hint.name in ("int", "float") and used.name in ("money", "percent"):
        return Kind("whole " + used.name if hint.name == "int" else used.name)
    if hint.name == "str" and used.name in ("email", "url", "str"):
        return Kind(used.name, options=used.options)
    if hint.name == "any":
        return used
    if hint.name == "union":
        return Kind("union", tuple(_narrow(k, used) for k in hint.inner))
    return hint


def param_kind(
    name: str,
    annotation: ast.expr | None,
    default: ast.expr | None,
    clues: Clues,
    classes: dict[str, ClassInfo],
) -> Kind:
    used = clues.kind((name,), name) or from_name(name)
    if annotation is not None:
        hint = kind_from_annotation(annotation, classes)
        if (
            hint.name == "dict"
            and len(hint.inner) == 2
            and hint.inner[1].name == "float"
            and re.search(r"price|cost|fee|amount|total", name)
        ):
            hint = Kind("dict", (hint.inner[0], Kind("money")))
        return _narrow(hint, used)
    if isinstance(default, ast.Constant) and default.value is not None:
        base = Kind(type(default.value).__name__, sure=False)
        return (
            used
            if used
            and used.name in ("money", "percent", "email", "url")
            and base.name in ("int", "float", "str")
            else base
        )
    return used or ANY
