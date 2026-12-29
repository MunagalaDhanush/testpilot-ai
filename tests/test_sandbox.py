import pytest

from testpilot.model import Case
from testpilot.reader import read_module
from testpilot.sandbox import Caller, LoadError, Project


def call(source, name, **args):
    fn = next(f for f in read_module("m.py", source).functions if f.name == name)
    return Caller(Project({"m.py": source}), fn)(Case(tuple((k, v) for k, v in args.items())))


def test_a_call_returns_value_lines_and_type():
    o = call("def f(a):\n    if a > 1:\n        return 'big'\n    return 'small'\n", "f", a="5")
    assert (o.how, o.value, o.type, set(o.lines)) == ("returned", "'big'", "str", {2, 3})


def test_an_endless_loop_is_stopped():
    o = call("def f(a):\n    while True:\n        a += 1\n", "f", a="1")
    assert (o.how, o.type) == ("stopped", "TooLong")


def test_code_cannot_swallow_the_stop_signal():
    o = call(
        "def f(a):\n    while True:\n        try:\n            a += 1\n        except Exception:\n            pass\n",
        "f",
        a="1",
    )
    assert o.type == "TooLong"


@pytest.mark.parametrize(
    "body",
    [
        "import os\ndef f(p):\n    getattr(os, 'rem' + 'ove')(p)\n",
        "import builtins\ndef f(p):\n    getattr(builtins, 'op' + 'en')(p, 'w')\n",
        "import subprocess\nrun = subprocess\ndef f(p):\n    getattr(run, 'Po' + 'pen')([p])\n",
    ],
)
def test_side_effects_are_blocked_even_when_hidden(body, tmp_path):
    target = tmp_path / "keep.txt"
    target.write_text("safe")
    o = call(body, "f", p=repr(str(target)))
    assert (o.how, o.type) == ("stopped", "NotAllowed")
    assert target.read_text() == "safe"


def test_a_missing_package_does_not_stop_the_rest_of_the_file():
    source = "import nothing_like_this as n\nfrom other_missing import cache\n@cache(3)\ndef f(a):\n    return a + 1\ndef g(a):\n    return n.run(a)\n"
    assert call(source, "f", a="1").value == "2"
    assert call(source, "g", a="1").type == "OutsideCode"


def test_files_import_each_other_and_leave_no_trace():
    import sys

    files = {
        "shop/a.py": "from shop.b import two\ndef f(x):\n    return two() + x\n",
        "shop/b.py": "def two():\n    return 2\n",
    }
    fn = read_module("shop/a.py", files["shop/a.py"]).functions[0]
    assert Caller(Project(files), fn)(Case((("x", "1"),))).value == "3"
    assert "shop.b" not in sys.modules


def test_a_file_that_fails_to_load_says_why():
    source = "1 / 0\ndef f(a): return a\n"
    fn = read_module("m.py", source).functions[0]
    with pytest.raises(LoadError, match="ZeroDivisionError"):
        Caller(Project({"m.py": source}), fn)


def test_errors_say_whether_the_code_raised_them_on_purpose():
    source = "def f(a):\n    if a < 0:\n        raise ValueError('no')\n    return 1 / a\n"
    assert call(source, "f", a="-1").on_purpose is True
    assert call(source, "f", a="0").on_purpose is False


def test_changed_arguments_and_printed_text_are_noticed():
    o = call("def f(a):\n    a.append(1)\n    print('hi')\n", "f", a="[]")
    assert (o.changed, o.printed) == ({"a": "[1]"}, "hi\n")


def test_async_and_generator_functions_run():
    assert call("async def f(a):\n    return a\n", "f", a="1").value == "1"
    assert call("def f(a):\n    yield a\n    yield a\n", "f", a="1").value == "[1, 1]"


def test_position_only_parameters_work():
    assert call("def f(a, b, /):\n    return a - b\n", "f", a="5", b="2").value == "3"
