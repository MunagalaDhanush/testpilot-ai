"""Plain words for people who do not read code."""

from testpilot.cli import main


def first(s, name):
    return next(f for f in s._findings() if f.function.endswith(":" + name) and f.weight >= 50)


def test_the_office_sample_holds_five_mistakes(opened):
    s = opened("office")
    asked = {f.function.split(":")[-1] for f in s._findings() if f.weight >= 50}
    assert asked == {"late_fee", "approver", "commission", "split_budget", "average_expense"}


def test_a_question_becomes_a_message_without_code(opened):
    s = opened("office")
    text = s.message(first(s, "late_fee").id)
    assert "when amount is 100 and days late is 30, the result is 0" in text
    assert "What it is meant to do: A fee of 2 percent" in text
    assert "The rule includes 30 itself, but the software leaves it out." in text
    assert "late_fee" not in text
    crash = s.message(first(s, "commission").id)
    assert "stops with an error" in crash
    assert "UnboundLocalError" not in crash


def test_the_report_follows_the_answers(opened):
    s = opened("office")
    f = first(s, "late_fee")
    assert "Please decide" in s.report("Pay rules")
    s.answer(f.id, "no", "2.0")
    page = s.report("Pay rules")
    assert "Confirmed mistakes" in page
    assert "but it should be 2" in page


def test_the_report_shows_what_an_update_changes(opened):
    page = opened("booking").report("Rates")
    assert "What the update changes" in page
    assert "Stay discount" in page


def test_code_in_a_report_cannot_become_part_of_the_page(one):
    s, _ = one(
        'def tag(name: str) -> str:\n    """Shows <b>name</b>."""\n    return "<script>x</script>" if name == "" else None\n'
    )
    page = s.report("<img src=x>")
    assert "<script" not in page
    assert "<img" not in page


def test_the_command_line_writes_the_report(tmp_path, monkeypatch, capsys):
    (tmp_path / "m.py").write_text("def half(n: int) -> float:\n    return n / 2\n")
    monkeypatch.chdir(tmp_path)
    assert main(["check", "m.py", "--report", "out.html"]) == 0
    assert "Half" in (tmp_path / "out.html").read_text() or "1 rule" in (tmp_path / "out.html").read_text()


def test_everyday_ways_to_write_a_limit(one):
    for rule, wrong in (
        ("A fee of 2 percent after invoices are 30 days late or more.", ">"),
        ("Free for parcels of 30 kilos or less.", "<"),
        ("Only from 30.", ">"),
    ):
        s, _ = one(f'def rule(n: int) -> int:\n    """{rule}"""\n    return 1 if n {wrong} 30 else 0\n')
        assert any(d.rule == "limit" for f in s._findings() for d in f.doubts), rule


def test_a_split_that_loses_a_cent_comes_with_the_right_split(opened):
    s = opened("office")
    f = first(s, "split_budget")
    assert f.doubts[0].expected == "[33.34, 33.33, 33.33]"


def test_a_correct_split_is_not_questioned(one):
    s, _ = one(
        '''
        def split(total: float, people: int) -> list[float]:
            """Shares that add up to the total."""
            if people < 1:
                raise ValueError("nobody")
            cents, left = divmod(round(total * 100), people)
            return [(cents + (i < left)) / 100 for i in range(people)]
        '''
    )
    assert not [f.call for f in s._findings() if f.weight >= 50]
