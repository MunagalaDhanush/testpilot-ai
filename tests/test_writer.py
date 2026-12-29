import ast

import pytest

from testpilot.check import run_pytest


@pytest.mark.parametrize("name", ["shop", "text", "booking"])
def test_written_tests_pass_in_pytest_when_every_result_is_confirmed(opened, name):
    s = opened(name)
    for f in s._findings():
        s.answer(f.id, "yes")
    result = s.check()
    assert result["ran"]
    assert [t for t in result["tests"] if not t["passed"]] == []
    assert result["passed"] > 15


def test_open_questions_are_left_out(opened):
    s = opened("shop")
    text = "\n".join(s.tests().values())
    assert "150.0" not in text
    assert "UnboundLocalError" not in text


def test_a_no_becomes_a_test_that_fails_until_the_code_is_fixed(opened):
    s = opened("shop")
    bug = next(f for f in s._findings() if f.call == "shipping(50.0)")
    assert "error" not in s.answer(bug.id, "no", "0.0")
    failing = [t for t in s.check()["tests"] if not t["passed"]]
    assert len(failing) == 1
    source = s.files["shop/pricing.py"].replace("if total > 50:", "if total >= 50:")
    s.update("shop/pricing.py", source)
    for f in s.outline()["functions"]:
        s.explore(f["id"])
    assert next(f for f in s._findings() if f.call == "shipping(50.0)").answer == "no"
    assert [t for t in s.check()["tests"] if not t["passed"]] == []


def test_the_file_is_plain_python_with_double_quotes(opened):
    for text in opened("text").tests().values():
        ast.parse(text)
        assert "import testpilot" not in text
        assert "'2m 5s'" not in text
        assert '"2m 5s"' in text


CASES = {
    "print": ("def hello(name: str):\n    print('Hi', name)\n", "capsys"),
    "method": (
        "class Box:\n    def __init__(self, n: int):\n        self.n = n\n    def add(self, k: int):\n        self.n += k\n",
        "box.n == ",
    ),
    "changed": ("def add_one(items: list[int]):\n    items.append(1)\n", "assert items == "),
    "nan": ("def f(a: float):\n    return float('nan') if a else 0.0\n", "nan_ok"),
    "date": (
        "from datetime import date, timedelta\ndef after(day: date) -> date:\n    return day + timedelta(days=1)\n",
        "from datetime import date",
    ),
    "enum": (
        "from enum import Enum\nclass Color(Enum):\n    RED = 1\n    BLUE = 2\ndef flip(c: Color) -> Color:\n    return Color.BLUE if c is Color.RED else Color.RED\n",
        "Color.RED",
    ),
    "async": ("async def f(a: int):\n    return a + 1\n", "asyncio.run"),
    "same names": (
        "class A:\n    def __init__(self, x: int):\n        self.x = x\n    def add(self, x: int) -> int:\n        return self.x + x\n",
        "a_x",
    ),
    "keyword only": ("def f(a: int, *, scale: int) -> int:\n    return a * scale\n", "scale=scale"),
}


@pytest.mark.parametrize("name", CASES)
def test_all_sorts_of_functions_give_working_tests(one, name):
    source, piece = CASES[name]
    s, _ = one(source)
    for f in s._findings():
        s.answer(f.id, "yes")
    text = s.tests()["tests/test_m.py"]
    assert piece in text
    result = s.check()
    assert result["ok"], result["output"]


def test_paths_that_leave_the_folder_are_ignored(tmp_path):
    run_pytest({"../../escape.py": "x = 1"}, {"tests/test_a.py": "def test_a():\n    assert True\n"})
    assert not (tmp_path.parent / "escape.py").exists()
