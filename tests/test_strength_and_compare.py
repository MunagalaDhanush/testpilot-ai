from testpilot.samples import sample
from testpilot.session import Session


def test_a_missed_bug_comes_with_a_call_that_catches_it(one):
    s, fid = one("def f(a: int) -> int:\n    if a > 100:\n        return a * 2\n    return a\n")
    s.explored[fid].findings = s.explored[fid].findings[:1]
    before = s.strength(fid)
    assert before["missed"] > 0
    assert all(p["cure"] for p in before["plants"] if p["state"] == "missed")
    after = s.adopt(fid)["strength"]
    assert after["missed"] == 0
    assert after["caught"] == before["caught"] + before["missed"]


def test_an_equal_change_is_not_counted_against_the_tests(one):
    s, fid = one("def biggest(a: int, b: int) -> int:\n    return a if a > b else b\n")
    plants = s.strength(fid)["plants"]
    same = [p for p in plants if p["after"] == "return a if a >= b else b"]
    assert [p["state"] for p in same] == ["harmless"]


def test_planting_does_not_change_the_code(opened):
    s = opened("shop")
    text = dict(s.project.files)
    for fid in s.explored:
        s.strength(fid)
    assert s.project.files == text


def test_every_hidden_change_in_the_sample_request_is_found(opened):
    s = opened("booking")
    state = {c["name"]: c for c in s.compare()}
    assert {n for n, c in state.items() if c["state"] == "different"} == {
        "stay_discount",
        "nightly_rate",
        "stay_price",
        "guest_name",
    }
    assert state["cancellation_fee"]["state"] == "same"
    d = state["stay_discount"]["differences"][0]
    assert (d["call"], d["before"]["text"], d["after"]["text"]) == ("stay_discount(7)", "15", "5")


def test_a_real_tidy_up_shows_no_difference():
    old = {
        "m.py": "def f(a: int) -> str:\n    if a > 3:\n        return 'big'\n    else:\n        return 'small'\n"
    }
    new = {"m.py": "def f(a: int) -> str:\n    return 'big' if a > 3 else 'small'\n"}
    assert [c["state"] for c in Session(new, old).compare()] == ["same"]


def test_added_removed_and_affected_functions_are_told_apart():
    old = {
        "m.py": "def rate(): return 2\ndef price(n: int): return n * rate()\ndef gone(): return 1\ndef other(): return 0\n"
    }
    new = {
        "m.py": "def rate(): return 3\ndef price(n: int): return n * rate()\ndef fresh(): return 1\ndef other(): return 0\n"
    }
    rows = {c["name"]: c for c in Session(new, old).compare()}
    assert {n: c["state"] for n, c in rows.items()} == {
        "rate": "different",
        "price": "different",
        "fresh": "added",
        "gone": "removed",
    }
    assert rows["price"]["reached_by"] == "rate"


def test_the_comment_mentions_changes_and_open_questions(opened):
    text = opened("booking").comment()
    assert "4 functions behave differently" in text
    assert "`stay_discount(7)`" in text
    assert "It cannot know what you meant" in text


def test_samples_hold_what_they_promise():
    assert set(sample("booking")) >= {"title", "about", "files", "before", "request"}
