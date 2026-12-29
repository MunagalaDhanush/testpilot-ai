import json

import pytest

from testpilot.advise import advise, facts, reply


def first(s, call):
    return next(f for f in s._findings() if f.call == call)


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("", "Say what"),
        ("hello", "needs quotes"),
        ("raises Oops", "no error called"),
        ("1 +", "Write it as"),
        ("1 + 1", "not a calculation"),
        ("3.99", "gives now"),
    ],
)
def test_a_no_needs_a_usable_right_answer(opened, text, problem):
    s = opened("shop")
    assert problem in s.answer(first(s, "shipping(50.0)").id, "no", text)["error"]
    assert s.answers == {}


def test_answers_can_be_changed_and_taken_back(opened):
    s = opened("shop")
    f = first(s, "shipping(50.0)")
    waiting = s.summary()["waiting"]
    assert s.answer(f.id, "yes")["summary"]["waiting"] == waiting - 1
    assert s.answer(f.id, None)["summary"]["waiting"] == waiting


def test_work_is_saved_and_restored(opened):
    from testpilot.samples import sample
    from testpilot.session import Session

    s = opened("shop")
    s.answer(first(s, "shipping(50.0)").id, "no", "0.0")
    s.try_call("shop/pricing.py:discounted", "discounted(50, 20)")
    saved = json.loads(json.dumps(s.save()))
    again = Session(sample("shop")["files"])
    again.restore(saved)
    for f in again.outline()["functions"]:
        again.explore(f["id"])
    assert first(again, "shipping(50.0)").expected == "0.0"
    assert first(again, "discounted(50, 20)").outcome.value == "40.0"


def test_a_typed_call_must_be_a_call_to_this_function(opened):
    s = opened("shop")
    assert "Write one call" in s.try_call("shop/pricing.py:discounted", "print(1)")["error"]
    assert "Write one call" in s.try_call("shop/pricing.py:discounted", "discounted(")["error"]


def test_a_fix_is_run_against_every_example(opened):
    s = opened("shop")
    fid = "shop/pricing.py:shipping"
    s.answer(first(s, "shipping(50.0)").id, "no", "0.0")
    source = s.by_id[fid].source
    good = s.try_fix(fid, source.replace("> 50", ">= 50"))
    assert good["ok"]
    assert "if total >= 50:" in good["file"]
    bad = s.try_fix(fid, "def shipping(total: float, member: bool = False) -> float:\n    return 0.0")
    assert not bad["ok"]
    assert "error" in s.try_fix(fid, "import os")
    assert "> 50" in s.files["shop/pricing.py"]


def test_an_ai_idea_only_becomes_a_question(opened):
    s = opened("text")
    fid = "text_tools.py:parse_duration"
    out = s.consider(
        fid,
        [
            {
                "call": "parse_duration('1h 5m')",
                "expected": "3900",
                "quote": "a length of time",
                "why": "Hours are a length of time.",
            },
            {
                "call": "parse_duration('2m 5s')",
                "expected": "125",
                "quote": "2m 5s",
                "why": "It is the example.",
            },
            {"call": "__import__('os')", "expected": "1", "quote": "", "why": ""},
        ],
    )
    row = next(f for f in out["exploration"]["findings"] if f["call"] == "parse_duration('1h 5m')")
    assert (row["asks"], row["answer"], row["doubts"][0]["expected"], row["outcome"]["text"]) == (
        True,
        None,
        "3900",
        "300",
    )


def test_the_picture_covers_each_side_of_a_limit(opened):
    s = opened("shop")
    e = s.envelope("shop/pricing.py:shipping")
    assert (e["x"]["name"], e["y"]["marks"]) == ("total", ["off", "on"])
    assert len(e["ways"]) == 4
    assert len(e["height"][0]) == len(e["x"]["marks"])
    json.dumps(e)


@pytest.mark.parametrize("place", ["home", "map", "questions", "function", "changes", "strength", "ship"])
def test_the_companion_answers_every_question_it_offers(opened, place):
    s = opened("booking")
    fid = "hotel/rates.py:stay_price"
    a = advise(s, place, fid)
    assert a["say"]
    for q in a["asks"]:
        r = reply(s, q, place, fid)
        assert r["sure"], q
        assert r["text"]


def test_facts_for_the_ai_stay_within_limits(opened):
    rows = facts(opened("shop"), "shop/pricing.py:discounted")
    assert len(rows) <= 60
    assert all(len(r) < 3000 for r in rows)
