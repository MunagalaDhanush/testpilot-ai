import pytest


def rules(session, fid):
    return {d.rule for f in session.explored[fid].findings for d in f.doubts}


PLANTED = {
    "shop": {
        "discounted": "negative",
        "shipping": "limit",
        "loyalty_points": "crash",
        "average_order": "crash",
        "best_price": "nothing",
        "split_bill": "sum",
        "checkout": "negative",
        "cheapest_first": "changes input",
        "add_tag": "memory",
    },
    "text": {"initials": "crash", "shorten": "too long", "password_strength": "limit"},
}


@pytest.mark.parametrize(
    ("name", "function", "rule"), [(n, f, r) for n, fs in PLANTED.items() for f, r in fs.items()]
)
def test_every_planted_mistake_becomes_a_question(opened, name, function, rule):
    s = opened(name)
    fid = next(f.id for f in s.functions if f.name == function)
    assert rule in rules(s, fid)


def test_correct_code_gets_no_questions(one):
    s, fid = one('''
        def shipping(total: float) -> float:
            """Free for orders of 50 or more, otherwise 5."""
            if total < 0:
                raise ValueError("total must not be negative")
            return 0.0 if total >= 50 else 5.0
    ''')
    assert [f.call for f in s.explored[fid].findings if f.weight >= 50] == []


def test_a_wrong_docstring_example_is_the_first_question(one):
    s, fid = one(
        'def double(n: int) -> int:\n    """Twice as much.\n\n    >>> double(4)\n    8\n    """\n    return n * 3\n'
    )
    first = s.explored[fid].findings[0]
    assert (first.call, first.doubts[0].rule, first.doubts[0].expected) == ("double(4)", "promise", "8")


def test_both_sides_of_a_hidden_limit_are_found(one):
    s, fid = one(
        "def grade(points: int) -> str:\n    limit = 30 + 37\n    return 'pass' if points >= limit else 'fail'\n"
    )
    calls = {f.call: f.outcome.value for f in s.explored[fid].findings}
    assert calls["grade(66)"] == "'fail'"
    assert calls["grade(67)"] == "'pass'"


def test_exploring_twice_gives_the_same_result(one):
    source = "def f(a: int, b: str):\n    return a * len(b) if a > 3 else b.upper()\n"
    (a, i), (b, j) = one(source), one(source)
    assert [f.call for f in a.explored[i].findings] == [f.call for f in b.explored[j].findings]


def test_labels_are_never_repeated(opened):
    for name in ("shop", "text", "booking"):
        for e in opened(name).explored.values():
            labels = [f.label for f in e.findings]
            assert len(labels) == len(set(labels))


def test_classes_and_dataclasses_are_built(one):
    s, fid = one("""
        from dataclasses import dataclass
        @dataclass
        class Line:
            price: float
            qty: int = 1
        def total(lines: list[Line]) -> float:
            return sum(x.price * x.qty for x in lines)
    """)
    assert any("Line(price=" in f.call for f in s.explored[fid].findings)


def test_a_replaced_function_is_not_reported_as_tested(one):
    s, fid = one("def f(a: int):\n    return a\nf = len\n")
    assert "replaces this function" in s.explored[fid].problem


def test_a_limit_inside_min_or_a_difference_is_tried(one):
    s, fid = one(
        "def pay(hours: float, rate: float) -> float:\n    return min(hours, 40) * rate + max(hours - 40, 0) * rate * 1.5\n"
    )
    tried = {float(dict(t.case.args)["hours"]) for t in s.explored[fid].trials}
    assert {39.99, 40.0, 40.01} <= tried
