"""Read Python source and list what can be tested. Nothing here runs the code."""

from __future__ import annotations

import ast
import doctest
import posixpath
import re
from dataclasses import dataclass, field, replace

from .clues import Clues, _narrow, constants, from_name, kind_from_annotation, param_kind
from .model import Example, Function, Kind, Param

# Calls that reach outside the program. Their results change, or they do something real.
OUTSIDE = {
    "network": ("requests.", "httpx.", "urllib.", "socket.", "aiohttp.", "boto3.", "smtplib."),
    "files": ("open", "os.remove", "os.rename", "os.mkdir", "os.makedirs", "shutil.", "pathlib."),
    "programs": ("subprocess.", "os.system", "os.popen", "sys.exit", "exit", "quit"),
    "clock": (
        "datetime.now",
        "datetime.today",
        "datetime.utcnow",
        "datetime.datetime.now",
        "datetime.datetime.today",
        "datetime.datetime.utcnow",
        "datetime.date.today",
        "date.today",
        "time.time",
        "time.monotonic",
        "time.perf_counter",
        "time.localtime",
    ),
    "chance": ("random.", "secrets.", "uuid.uuid1", "uuid.uuid4", "os.urandom"),
    "typing": ("input", "getpass."),
}
WHY_SKIP = {
    "network": (
        "It talks to the network.",
        "Move the calculation into its own function and pass the reply in.",
    ),
    "files": ("It works with files on disk.", "Pass the text in, and read the file somewhere else."),
    "programs": (
        "It starts or stops programs.",
        "Keep the decision in its own function, and start the program elsewhere.",
    ),
    "clock": (
        "Its result depends on the current time.",
        "Add a parameter for the time, such as now, and pass it in.",
    ),
    "chance": (
        "Its result is random.",
        "Add a parameter for the random generator, and pass a seeded one in.",
    ),
    "typing": ("It waits for someone to type.", "Pass the text in as a parameter."),
}


@dataclass
class ClassInfo:
    name: str
    params: list[Param]
    enum: list[str] = field(default_factory=list)
    plain: bool = True  # False when TestPilot cannot build one


@dataclass
class Module:
    path: str
    name: str
    source: str
    functions: list[Function]
    classes: dict[str, ClassInfo]
    error: str | None = None


def module_name(path: str) -> str:
    """`src/shop/pricing.py` is imported as `shop.pricing`."""
    parts = posixpath.normpath(path).removesuffix(".py").split("/")
    if len(parts) > 1 and parts[0] in ("src", "lib", "python"):
        parts = parts[1:]
    if parts[-1] == "__init__" and len(parts) > 1:
        parts = parts[:-1]
    return ".".join(parts)


def dotted(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = dotted(node.value)
        return f"{base}.{node.attr}" if base else node.attr
    return ""


def read_module(path: str, source: str, known: dict[str, ClassInfo] | None = None) -> Module:
    name = module_name(path)
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError) as error:
        line = getattr(error, "lineno", None)
        where = f" on line {line}" if line else ""
        text = getattr(error, "msg", str(error))
        return Module(path, name, source, [], {}, f"Python cannot read this file{where}: {text}.")

    classes = dict(known or {})
    own = {n.name: _class(n, classes) for n in tree.body if isinstance(n, ast.ClassDef)}
    classes |= own
    # A second look, now that classes can refer to each other.
    own = {n.name: _class(n, classes) for n in tree.body if isinstance(n, ast.ClassDef)}
    classes |= own
    aliases = _aliases(tree)
    tables = _tables(tree)
    found: list[Function] = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            found.append(_function(node, path, name, source, classes, aliases, tables))
        elif isinstance(node, ast.ClassDef) and not own[node.name].enum:
            for item in node.body:
                if isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef) and not (
                    item.name.startswith("__") and item.name != "__call__"
                ):
                    found.append(_function(item, path, name, source, classes, aliases, tables, node))
    return Module(path, name, source, found, own)


def _tables(tree: ast.Module) -> dict[str, list[str]]:
    """Dictionaries and lists at the top of the file, with the keys a lookup may use."""
    out = {}
    for s in tree.body:
        targets = (
            s.targets if isinstance(s, ast.Assign) else [s.target] if isinstance(s, ast.AnnAssign) else []
        )
        value = getattr(s, "value", None)
        keys = (
            value.keys
            if isinstance(value, ast.Dict)
            else value.elts
            if isinstance(value, ast.Set | ast.List | ast.Tuple)
            else []
        )
        names = [
            ast.unparse(k) for k in keys if isinstance(k, ast.Constant) and isinstance(k.value, int | str)
        ]
        for t in targets:
            if isinstance(t, ast.Name) and names:
                out[t.id] = names[:12]
    return out


def share_hints(functions: list[Function]) -> None:
    """When a function hands a parameter on, what the next one compares it with matters here too."""
    by_name: dict[str, list[Function]] = {}
    for f in functions:
        by_name.setdefault(f.short, []).append(f)
    for _ in range(2):
        for f in functions:
            for i, p in enumerate(f.params):
                extra: list[str] = []
                kind = p.kind
                for mine, callee, spot in f.passes:
                    if mine != p.name or len(by_name.get(callee, [])) != 1:
                        continue
                    params = by_name[callee][0].params
                    q = next((x for k, x in enumerate(params) if spot in (k, x.name)), None)
                    if q:
                        extra += [n for n in q.near if n not in p.near]
                        if kind.name == "any":
                            kind = q.kind
                if extra or kind is not p.kind:
                    f.params[i] = replace(p, near=(*p.near, *dict.fromkeys(extra)), kind=kind)


def _aliases(tree: ast.Module) -> dict[str, str]:
    """Undo `import datetime as dt` and `from random import choice`, so calls can be recognized."""
    out: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                out[a.asname or a.name.split(".")[0]] = a.name if a.asname else a.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            for a in node.names:
                out[a.asname or a.name] = f"{node.module}.{a.name}"
    return out


def _is_dataclass(node: ast.ClassDef) -> bool:
    return any(
        dotted(d.func if isinstance(d, ast.Call) else d).endswith("dataclass") for d in node.decorator_list
    )


def _class(node: ast.ClassDef, classes: dict[str, ClassInfo]) -> ClassInfo:
    bases = [dotted(b) for b in node.bases]
    if any(b.split(".")[-1] in ("Enum", "StrEnum", "IntEnum", "Flag") for b in bases):
        names = [
            t.id
            for s in node.body
            if isinstance(s, ast.Assign)
            for t in s.targets
            if isinstance(t, ast.Name) and not t.id.startswith("_")
        ]
        return ClassInfo(node.name, [], [f"{node.name}.{n}" for n in names])
    if any(b.split(".")[-1] in ("NamedTuple", "BaseModel") for b in bases) or _is_dataclass(node):
        params = []
        for s in node.body:
            if isinstance(s, ast.AnnAssign) and isinstance(s.target, ast.Name):
                if "ClassVar" in ast.unparse(s.annotation):
                    continue
                about = f"{node.name}_{s.target.id}" if s.target.id in ("name", "title") else s.target.id
                kind = _narrow(kind_from_annotation(s.annotation, classes), from_name(about))
                params.append(Param(s.target.id, kind, _field_default(s.value)))
        inherited = [p for b in bases if b in classes for p in classes[b].params]
        mine = {p.name for p in params}
        return ClassInfo(node.name, [p for p in inherited if p.name not in mine] + params)
    for s in node.body:
        if isinstance(s, ast.FunctionDef) and s.name == "__init__":
            return ClassInfo(node.name, _params(s, classes, skip_first=True), plain=_simple(s))
    parent = next((classes[b] for b in bases if b in classes), None)
    if parent:
        return ClassInfo(node.name, parent.params, plain=parent.plain)
    plain = all(b in ("object", "Exception", "ValueError") for b in bases)
    return ClassInfo(node.name, [], plain=plain)


def _simple(init: ast.FunctionDef) -> bool:
    return not init.args.vararg and not init.args.kwarg


def _field_default(value: ast.expr | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, ast.Call) and dotted(value.func).endswith("field"):
        for k in value.keywords:
            if k.arg == "default":
                return ast.unparse(k.value)
            if k.arg == "default_factory":
                return {"list": "[]", "dict": "{}", "set": "set()"}.get(ast.unparse(k.value), "...")
        return None
    return ast.unparse(value)


def _params(
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    classes: dict[str, ClassInfo],
    skip_first: bool,
    clues: Clues | None = None,
) -> list[Param]:
    clues = clues or Clues.of(node)
    positional = [*node.args.posonlyargs, *node.args.args]
    padding: list[ast.expr | None] = [None] * (len(positional) - len(node.args.defaults))
    pairs = list(zip(positional, [*padding, *node.args.defaults], strict=True))
    if skip_first:
        pairs = pairs[1:]
    out = []
    for arg, default in pairs:
        out.append(_param(arg, default, clues, classes, False))
    ahead = {a.arg for a in node.args.posonlyargs}
    out = [replace(p, position_only=p.name in ahead) for p in out]
    for arg, default in zip(node.args.kwonlyargs, node.args.kw_defaults, strict=True):
        out.append(_param(arg, default, clues, classes, True))
    return out


def _param(
    arg: ast.arg,
    default: ast.expr | None,
    clues: Clues,
    classes: dict[str, ClassInfo],
    keyword_only: bool,
) -> Param:
    kind = param_kind(arg.arg, arg.annotation, default, clues, classes)
    near = tuple(dict.fromkeys(clues.near.get((arg.arg,), [])))
    text = ast.unparse(default) if default is not None else None
    return Param(arg.arg, kind, text, keyword_only=keyword_only, near=near)


def _function(
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    path: str,
    module: str,
    source: str,
    classes: dict[str, ClassInfo],
    aliases: dict[str, str],
    tables: dict[str, list[str]],
    owner: ast.ClassDef | None = None,
) -> Function:
    marks = [dotted(d.func if isinstance(d, ast.Call) else d) for d in node.decorator_list]
    static, by_class = "staticmethod" in marks, "classmethod" in marks
    name = f"{owner.name}.{node.name}" if owner else node.name
    doc = ast.get_docstring(node) or ""
    calls, reaches = _calls(node, aliases)
    clues = Clues.of(node, tables)
    first = min([d.lineno for d in node.decorator_list], default=node.lineno)
    end = node.end_lineno or node.lineno
    info = classes[owner.name] if owner else None
    bound = bool(owner) and not static and not by_class
    out = Function(
        id=f"{path}:{name}",
        path=path,
        module=module,
        name=name,
        owner=owner.name if owner else None,
        params=_params(node, classes, bool(owner) and not static, clues),
        passes=clues.passes,
        make=info.params if info and bound else [],
        returns=ast.unparse(node.returns) if node.returns else None,
        doc=doc,
        line=first,
        end=end,
        source="\n".join(source.splitlines()[first - 1 : end]),
        complexity=_complexity(node),
        raises=_raises(node),
        calls=calls,
        reaches=reaches,
        examples=_examples(doc),
        is_async=isinstance(node, ast.AsyncFunctionDef),
        is_generator=any(isinstance(n, ast.Yield | ast.YieldFrom) for n in _inside(node)),
        is_property=any(m == "property" or m.endswith("cached_property") for m in marks),
        private=node.name.startswith("_"),
    )
    shown = _samples(doc)
    if shown:
        out.params = [
            replace(p, near=(*shown, *p.near))
            if p.kind.name == "str" and not any(n[0] in "'\"" for n in p.near)
            else p
            for p in out.params
        ]
    if any(m.endswith((".setter", ".deleter", "overload", "abstractmethod")) for m in marks):
        out.skip = "It has no result of its own to check."
    elif info and bound and not info.plain:
        out.skip = f"TestPilot could not work out how to build a {info.name}."
        out.tip = "Give the class a plain constructor with type hints."
    elif node.args.vararg and not out.params:
        out.skip = "It takes any number of values, so there is nothing to vary."
    else:
        for what in reaches:
            if what in WHY_SKIP:
                out.skip, out.tip = WHY_SKIP[what]
                break
    return out


def _inside(node: ast.AST) -> list[ast.AST]:
    """Everything in a function, but not in the functions defined inside it."""
    out, todo = [], list(ast.iter_child_nodes(node))
    while todo:
        n = todo.pop()
        out.append(n)
        if not isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda | ast.ClassDef):
            todo.extend(ast.iter_child_nodes(n))
    return out


def _complexity(node: ast.AST) -> int:
    """How many separate decisions there are, plus one."""
    n = 1
    for x in ast.walk(node):
        if isinstance(
            x, ast.If | ast.For | ast.AsyncFor | ast.While | ast.IfExp | ast.ExceptHandler | ast.Assert
        ):
            n += 1
        elif isinstance(x, ast.BoolOp):
            n += len(x.values) - 1
        elif isinstance(x, ast.comprehension):
            n += 1 + len(x.ifs)
        elif isinstance(x, ast.match_case):
            n += 1
    return n


def _raises(node: ast.AST) -> list[str]:
    out = []
    for x in _inside(node):
        if isinstance(x, ast.Raise) and x.exc:
            out.append(dotted(x.exc.func if isinstance(x.exc, ast.Call) else x.exc).split(".")[-1])
    return list(dict.fromkeys(filter(None, out)))


def _calls(node: ast.AST, aliases: dict[str, str]) -> tuple[list[str], list[str]]:
    calls: list[str] = []
    for x in ast.walk(node):
        if isinstance(x, ast.Call):
            text = dotted(x.func)
            head, _, rest = text.partition(".")
            full = aliases.get(head, head) + (f".{rest}" if rest else "")
            if full:
                calls.append(full)
    reaches = []
    for what, names in OUTSIDE.items():
        for c in calls:
            if any(
                c == n or (n.endswith(".") and c.startswith(n)) or (what == "clock" and c.endswith("." + n))
                for n in names
            ):
                if c in ("random.Random", "datetime.datetime.combine"):
                    continue
                reaches.append(what)
                break
    return list(dict.fromkeys(calls)), reaches


def _samples(doc: str) -> tuple[str, ...]:
    """Texts that the description shows, such as the 2m 5s in "a length of time such as 2m 5s"."""
    plain = " ".join(doc.split(">>>")[0].split())
    found = re.findall(
        r"\b(?:such as|like|for example,?|e\.g\.,?)\s+([^,.;()]{1,24}?)(?=[,.;()]|\s+(?:and|or|return|gives|becomes|into)\b|$)",
        plain,
        re.I,
    )
    found += [
        m
        for m in re.findall(r"[`\"']([^`\"'\s][^`\"']{0,24})[`\"']", plain)
        if not re.fullmatch(r"\w+\(?\)?", m) or any(c.isdigit() for c in m)
    ]
    return tuple(dict.fromkeys(repr(x.strip("`'\" ")) for x in found))[:4]


def _examples(doc: str) -> list[Example]:
    try:
        found = doctest.DocTestParser().get_examples(doc)
    except ValueError:
        return []
    out = []
    for e in found:
        want = e.want.strip()
        if e.exc_msg:
            want = "raises " + e.exc_msg.split(":")[0].strip()
        if want:
            out.append(Example(e.source.strip(), want))
    return out


__all__ = ["ClassInfo", "Kind", "Module", "constants", "dotted", "module_name", "read_module"]
