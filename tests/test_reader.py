import pytest

from testpilot.reader import module_name, read_module


def params(source, name=None):
    fns = read_module("m.py", source).functions
    fn = next(f for f in fns if name is None or f.name == name)
    return {p.name: p for p in fn.params}


@pytest.mark.parametrize(
    ("path", "name"),
    [
        ("shop/pricing.py", "shop.pricing"),
        ("src/shop/a.py", "shop.a"),
        ("a.py", "a"),
        ("pkg/__init__.py", "pkg"),
    ],
)
def test_module_names(path, name):
    assert module_name(path) == name


def test_kinds_come_from_type_hints():
    p = params(
        "from typing import Literal\ndef f(a: int, b: list[str], c: str | None, d: Literal['x', 'y']): ..."
    )
    assert [p[n].kind.name for n in "abcd"] == ["int", "list", "union", "choice"]
    assert p["d"].kind.options == ("'x'", "'y'")


def test_kinds_come_from_use_when_there_are_no_hints():
    source = """
def total(items, rate):
    out = 0
    for i in items:
        out += i["price"] * i["qty"]
    return out * rate
"""
    p = params(source)
    fields = dict(p["items"].kind.inner[0].fields)
    assert p["items"].kind.name == "list"
    assert set(fields) == {"price", "qty"}
    assert fields["price"].name == "money"


def test_limits_are_noted_and_handed_to_callers():
    from testpilot.reader import share_hints

    m = read_module(
        "m.py", "def fee(n: int):\n    return 1 if n > 14 else 0\ndef total(n: int):\n    return fee(n)\n"
    )
    share_hints(m.functions)
    assert "14" in m.functions[0].params[0].near
    assert "14" in m.functions[1].params[0].near


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        ("import requests\ndef f(u): return requests.get(u)", "network"),
        ("from datetime import datetime\ndef f(): return datetime.now()", "current time"),
        ("import random as r\ndef f(): return r.random()", "random"),
        ("def f(p): return open(p).read()", "files"),
    ],
)
def test_code_that_reaches_outside_is_skipped_with_advice(body, reason):
    fn = read_module("m.py", body).functions[0]
    assert reason in fn.skip
    assert fn.tip


def test_a_syntax_error_is_reported_with_its_line():
    m = read_module("m.py", "x = 1\ndef f(:\n")
    assert m.functions == []
    assert "line 2" in m.error


def test_docstring_examples_are_read():
    fn = read_module("m.py", 'def f(a):\n    """Do it.\n\n    >>> f(1)\n    2\n    """\n').functions[0]
    assert [(e.call, e.result) for e in fn.examples] == [("f(1)", "2")]
