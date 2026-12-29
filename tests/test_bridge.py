"""The website talks to the engine through one function that takes and gives JSON."""

import json

from testpilot import bridge


def call(method, **data):
    out = json.loads(bridge.call(method, json.dumps(data)))
    assert "error" not in out, out
    return out["ok"]


def test_a_whole_visit():
    shop = call("sample", name="shop")
    outline = call("open", files=shop["files"])
    ids = [f["id"] for f in outline["functions"]]
    results = [call("explore", id=i) for i in ids]
    assert all(r["findings"] for r in results)
    assert call("summary")["waiting"] > 5
    advice = call("advise", place="map")
    assert advice["say"] and advice["asks"]
    for question in advice["asks"]:
        assert call("reply", question=question, place="map")["text"]


def test_every_help_question_has_an_answer():
    rows = call("help")
    assert len(rows) > 12
    assert all(r["question"].endswith("?") and r["answer"] for r in rows)


def test_a_mistake_comes_back_as_an_error_and_not_as_a_crash():
    assert "error" in json.loads(bridge.call("no such thing", "{}"))


def test_the_companion_talks_about_the_question_on_screen():
    shop = call("sample", name="shop")
    ids = [f["id"] for f in call("open", files=shop["files"])["functions"]]
    odd = [f for i in ids for f in call("explore", id=i)["findings"] if f["asks"]]
    assert len({call("advise", place="questions", id=f["id"])["say"] for f in odd}) > 5
    call("answer", finding=odd[0]["id"], answer="yes")
    assert "Confirmed" in call("advise", place="questions", id=odd[0]["id"])["say"]
