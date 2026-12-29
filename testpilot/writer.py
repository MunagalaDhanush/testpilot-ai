"""Write the answers down as a normal pytest file that needs nothing from TestPilot."""

from __future__ import annotations

import ast
import io
import keyword
import re
import tokenize
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

from .labels import words
from .model import Finding, Function
from .values import IMPORTS

FORGETS = {"memory", "endless"}


@dataclass(frozen=True)
class Group:
    """Examples that fit in one test function, because they are called and checked the same way."""

    how: Literal["gives", "raises", "fix"]
    make: tuple[str, ...]
    args: tuple[str, ...]
    error: str = ""
    says: bool = False  # check the words of the error too
    after: tuple[str, ...] = ()
    changed: tuple[str, ...] = ()
    printed: bool = False
    style: str = ""


def usable(f: Finding) -> bool:
    """Can this example become a test?"""
    if f.answer == "skip":
        return False
    if f.answer == "no":
        return bool(f.expected)
    if f.outcome.how == "stopped" or any(d.rule in FORGETS for d in f.doubts):
        return False
    return not f.doubts or f.answer == "yes"


def test_path(path: str) -> str:
    stem = path.removesuffix(".py").split("/")
    if stem[0] in ("src", "lib", "python") and len(stem) > 1:
        stem = stem[1:]
    return "tests/test_" + "_".join(p for p in stem if p != "__init__") + ".py"


def write(path: str, module: str, functions: list[Function], findings: list[Finding]) -> str:
    """The test file for one source file. Empty when there is nothing to write."""
    by_function = {f.id: f for f in functions if f.path == path}
    chosen = [f for f in findings if f.function in by_function and usable(f)]
    if not chosen:
        return ""
    blocks: list[str] = []
    for fid, fn in by_function.items():
        mine = [f for f in chosen if f.function == fid]
        if mine:
            blocks += _function(fn, mine)
    body = "\n\n\n".join(blocks)
    return _double_quotes(_head(path, module, body, functions, chosen) + body + "\n")


def _head(path: str, module: str, body: str, functions: list[Function], chosen: list[Finding]) -> str:
    fails = sum(f.answer == "no" for f in chosen)
    lines = [
        f'"""Tests for {path}, written with TestPilot.',
        "",
        "Each example records what the code does. A person confirmed the surprising ones.",
    ]
    if fails:
        lines += [
            "",
            f"{fails} {'test fails' if fails == 1 else 'tests fail'} until the code is fixed. Look for the comment “Fails today”.",
        ]
    lines += ['"""', ""]
    used = {n.id for n in ast.walk(ast.parse(body)) if isinstance(n, ast.Name)}
    tops = {f.name.split(".")[0] for f in functions if f.path == path}
    classes = set(re.findall(r"\b([A-Z]\w+)\(", body)) | set(re.findall(r"\b([A-Z]\w+)\.\w", body))
    built_in = set(dir(__builtins__)) if not isinstance(__builtins__, dict) else set(__builtins__)
    own = sorted(
        (n for n in used & (tops | classes) if n not in IMPORTS and n not in built_in and n != "pytest"),
        key=lambda n: (n[0].islower(), n),
    )
    standard: dict[str, list[str]] = {}
    for n in sorted(used & set(IMPORTS)):
        standard.setdefault(IMPORTS[n], []).append(n)
    if "asyncio" in used:
        lines.append("import asyncio")
    if "re" in used:
        lines.append("import re")
    lines += [f"from {m} import {', '.join(ns)}" for m, ns in sorted(standard.items())]
    if lines[-1]:
        lines.append("")
    if "pytest" in used:
        lines += ["import pytest", ""]
    text = f"from {module} import {', '.join(own)}"
    if len(text) > 96:
        text = f"from {module} import (\n" + "".join(f"    {n},\n" for n in own) + ")"
    return "\n".join([*lines, text, "", "", ""])


def _function(fn: Function, findings: list[Finding]) -> list[str]:
    groups: dict[Group, list[Finding]] = {}
    for f in findings:
        o = f.outcome
        make, args = tuple(n for n, _ in f.case.make), tuple(n for n, _ in f.case.args)
        if f.answer == "no":
            error = f.expected.removeprefix("raises ").strip() if f.expected.startswith("raises ") else ""
            key = Group("fix", make, args, error)
        elif o.how == "raised":
            key = Group("raises", make, args, o.type, bool(o.message))
        else:
            style = _style(o.value, o.exact)
            key = Group(
                "gives", make, args, "", False, tuple(o.after), tuple(o.changed), bool(o.printed), style
            )
        groups.setdefault(key, []).append(f)
    taken: set[str] = set()
    out = []
    for key, group in groups.items():
        base = "test_" + fn.name.replace(".", "_").strip("_").lower()
        extra = [n for n in key.args if any(p.name == n and p.default is not None for p in fn.params)]
        name = base + {"raises": "_refuses_bad_values", "fix": "_after_the_fix"}.get(key.how, "")
        if extra:
            name += "_with_" + "_and_".join(extra)
        if name in taken and len(group) == 1:
            name = f"{base}_{re.sub(r'[^a-z0-9]+', '_', group[0].label.lower()).strip('_')}"[:70]
        first, n = name, 2
        while name in taken:
            name, n = f"{first}_{n}", n + 1
        taken.add(name)
        out.append(_test(fn, name, key, group))
    return out


def _style(value: str, exact: bool) -> str:
    if not exact:
        return "text"
    if value in ("True", "False", "None"):
        return value
    if re.fullmatch(r"-?\d+\.\d+(?:e[+-]?\d+)?", value):
        return "near"
    return "nan" if value == "float('nan')" else "equal"


def _test(fn: Function, name: str, key: Group, group: list[Finding]) -> str:
    how, make, args = key.how, key.make, key.args
    first = group[0]
    columns: list[tuple[str, list[str]]] = []
    renamed = {n: f"{fn.owner.lower() if fn.owner else 'its'}_{n}" if n in args else n for n in make}
    for n in make:
        columns.append((renamed[n], [dict(f.case.make)[n] for f in group]))
    for n in args:
        columns.append((n, [dict(f.case.args)[n] for f in group]))
    keyword_only = {p.name for p in fn.params if p.keyword_only}
    required = [p.name for p in fn.params if p.default is None]

    position_only = {p.name for p in fn.params if p.position_only}

    def given(n: str) -> str:
        if n in position_only:
            return n
        spot = [p.name for p in fn.params].index(n)
        in_order = list(args[: spot + 1]) == [p.name for p in fn.params][: spot + 1]
        return n if in_order and n not in keyword_only and n in required else f"{n}={n}"

    call_args = ", ".join(given(n) for n in args)
    if fn.owner:
        static = not fn.make and ("@staticmethod" in fn.source or "@classmethod" in fn.source)
        thing = fn.owner if static else f"{fn.owner}({', '.join(f'{n}={renamed[n]}' for n in make)})"
        call = f"{{}}.{fn.short}" + ("" if fn.is_property else f"({call_args})")
    else:
        thing, call = "", f"{fn.short}({call_args})"
    if fn.is_generator:
        call = f"list({call})"
    if fn.is_async:
        call = f"asyncio.run({call})"

    body: list[str] = []
    params = [c for c, _ in columns]
    fixtures: list[str] = []
    if how == "raises" or (how == "fix" and key.error):
        error = key.error
        full = call.format(thing) if thing else call
        if key.says:
            columns.append(("message", [repr(f.outcome.message) for f in group]))
            body = [f"with pytest.raises({error}, match=re.escape(message)):", f"    {full}"]
        else:
            body = [f"with pytest.raises({error}):", f"    {full}"]
    else:
        style = "equal"
        expected = [f.expected for f in group] if how == "fix" else [f.outcome.value for f in group]
        if how == "fix":
            style = "near" if all(re.fullmatch(r"-?\d+\.\d+", x) for x in expected) else "equal"
        else:
            style = key.style
        target = fn.owner.lower() if fn.owner else ""
        if target in params or keyword.iskeyword(target):
            target += "_"
        if key.after and thing:
            body.append(f"{target} = {thing}")
            full = call.format(target)
        else:
            full = call.format(thing) if thing else call
        checks = key.after or key.changed or key.printed
        if style == "None" and checks:
            body.append(full)
        elif style in ("True", "False"):
            body.append(f"assert {full} is {style}")
        elif style == "None":
            body.append(f"assert {full} is None")
        elif style == "nan":
            body.append(f"assert {full} == pytest.approx(float('nan'), nan_ok=True)")
        else:
            columns.append(("expected", expected if style != "text" else [repr(x) for x in expected]))
            right = "pytest.approx(expected)" if style == "near" else "expected"
            body.append(f"assert {'str(' + full + ')' if style == 'text' else full} == {right}")
        for a in key.after:
            columns.append((f"{a.strip('_')}_after", [f.outcome.after[a] for f in group]))
            body.append(f"assert {target}.{a} == {a.strip('_')}_after")
        for c in key.changed:
            columns.append((f"{c}_after", [f.outcome.changed[c] for f in group]))
            body.append(f"assert {c} == {c}_after")
        if key.printed:
            fixtures.append("capsys")
            columns.append(("printed", [repr(f.outcome.printed) for f in group]))
            body.append("assert capsys.readouterr().out == printed")

    notes = [_note(f) for f in group]
    if len(group) == 1:
        lines = [f"def {name}({', '.join(fixtures)}):"]
        if notes[0]:
            lines.append(f"    # {notes[0]}")
        # A value that the call changes needs a name, so that it can be looked at afterwards.
        kept = set(first.outcome.changed) if how == "gives" else set()
        lines += [f"    {c} = {vs[0]}" for c, vs in columns if c in kept]
        text = _put("\n".join(body), {c: vs[0] for c, vs in columns if c not in kept})
        return "\n".join([*lines, *("    " + x for x in text.split("\n"))])

    names = [c for c, _ in columns]
    head = f'"{names[0]}"' if len(names) == 1 else "(" + ", ".join(f'"{n}"' for n in names) + ")"
    lines = ["@pytest.mark.parametrize(", f"    {head},", "    ["]
    for i, f in enumerate(group):
        if notes[i]:
            lines.append(f"        # {notes[i]}")
        values = ", ".join(vs[i] for _, vs in columns)
        one = f"        pytest.param({values}, id={f.label!r}),"
        if len(one) > 100:
            parts = "".join(f"            {vs[i]},\n" for _, vs in columns)
            one = f"        pytest.param(\n{parts}            id={f.label!r},\n        ),"
        lines.append(one)
    lines += ["    ],", ")", f"def {name}({', '.join([*names, *fixtures])}):"]
    return "\n".join([*lines, *("    " + x for x in body)])


def _put(text: str, values: dict[str, str]) -> str:
    """Write each value where its name stands, but not in `name=`, `.name` or inside quotes."""
    if not values:
        return text
    names = "|".join(sorted(map(re.escape, values), key=len, reverse=True))
    return re.sub(rf"(?<![\w.'\"])({names})(?![\w'\"]|\s*=[^=])", lambda m: values[m.group(1)], text)


def _double_quotes(source: str) -> str:
    """The usual style for Python code: double quotes, unless the text has some inside."""
    lines = source.splitlines(keepends=True)
    for t in tokenize.generate_tokens(io.StringIO(source).readline):
        if (
            t.type == tokenize.STRING
            and t.string[0] == "'"
            and '"' not in t.string
            and "\\'" not in t.string
            and not t.string.startswith("'''")
        ):
            (row, start), (_, end) = t.start, t.end
            line = lines[row - 1]
            lines[row - 1] = f'{line[:start]}"{t.string[1:-1]}"{line[end:]}'
    return "".join(lines)


def _note(f: Finding) -> str:
    if f.answer == "no":
        now = (
            f"raises {f.outcome.type}"
            if f.outcome.how == "raised"
            else f"gives {f.outcome.value}"
            if f.outcome.how == "returned"
            else "never finishes"
        )
        return f"Fails today: it {now if len(now) < 80 else now[:77] + '...'}"
    if f.answer == "yes" and f.doubts:
        return f"Confirmed: {f.doubts[0].why}"
    return ""


def summary(findings: Iterable[Finding]) -> dict[str, int]:
    fs = list(findings)
    return {
        "tests": sum(usable(f) for f in fs),
        "bugs": sum(f.answer == "no" for f in fs),
        "waiting": sum(bool(f.doubts) and f.answer is None for f in fs),
    }


__all__ = ["summary", "test_path", "usable", "words", "write"]
