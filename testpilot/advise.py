"""What the companion says. It reads the work and follows fixed rules, so it needs no AI."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

from .help import HELP

if TYPE_CHECKING:
    from .session import Session

ERRORS = {
    "ZeroDivisionError": "Something was divided by zero. Often a list was empty, so its length was 0.",
    "KeyError": "A dictionary was asked for a key it does not have.",
    "IndexError": "A list or a text was asked for a position it does not have. An empty one is the usual cause.",
    "UnboundLocalError": "A variable was used before any branch gave it a value. Often an if has no else.",
    "TypeError": "Two values of kinds that do not mix were combined, or a call had the wrong number of values.",
    "ValueError": "The kind of value was right, but not the value itself.",
    "AttributeError": "The value does not have the method or field that was used. It is often None.",
    "RecursionError": "The function kept calling itself without reaching an end.",
}


def _first(session: Session, fid: str | None) -> dict[str, Any] | None:
    waiting = [
        f
        for f in session._findings()
        if f.weight >= 50 and f.answer is None and (fid is None or f.function == fid)
    ]
    waiting.sort(key=lambda f: -f.weight)
    return session._show(waiting[0]) if waiting else None


def _count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def advise(session: Session | None, place: str, fid: str | None = None) -> dict[str, Any]:
    """`place` is home, map, questions, function, changes, strength or ship."""
    if session is None or place == "home":
        return {
            "mood": "idle",
            "say": "I run your code, find what looks odd, and ask you about it.",
            "tips": [],
            "asks": [
                "I am new to testing. What is a test?",
                "Who is it for at work?",
                "Where does my code run?",
                "Which code can it test?",
            ],
        }
    s = session.summary()
    found = session._findings()
    explored = [e for e in session.explored.values() if not e.problem]
    skipped = [e for e in session.explored.values() if e.problem]
    caught, missed = (sum(getattr(x, k) for x in session.strengths.values()) for k in ("caught", "missed"))
    tips: list[dict[str, Any]] = []
    asks: list[str] = []
    mood = "idle"
    top = _first(session, fid if place == "function" else None)
    shown = next((f for f in found if f.id == fid), None) if place == "questions" else None
    if shown and shown.answer is None:
        top = session._show(shown)
    fn = session.by_id.get(fid) if fid else None

    if place == "map":
        if s["waiting"]:
            say = f"{_count(s['waiting'], 'result needs', 'results need')} your judgment. Start with the strangest one."
            tips.append(
                {
                    "text": f"{top['call']} looks odd.",
                    "why": top["doubts"][0]["why"],
                    "go": "questions",
                    "button": "Look at it",
                }
                if top
                else {}
            )
        elif explored:
            say = "Nothing is waiting for you. Next, see whether the tests are strong enough."
            tips.append(
                {
                    "text": "Plant some bugs",
                    "why": "It shows which mistakes the tests would miss.",
                    "go": "strength",
                    "button": "Check the strength",
                }
            )
        else:
            say = "I could not run any of these functions on their own."
        if skipped:
            tips.append(
                {
                    "text": f"{_count(len(skipped), 'function was', 'functions were')} skipped.",
                    "why": skipped[0].tip or skipped[0].problem,
                }
            )
        asks = [
            "What should I look at first?",
            "Which function is riskiest?",
            "What was skipped?",
            "What is the picture of a function?",
        ]
    elif place == "questions":
        if shown and shown.answer == "no":
            say = "Good catch. This result is now a bug with a test that fails until the code is fixed."
        elif shown and shown.answer == "yes":
            say = "Confirmed. This result is now a test, so nobody can change it by accident."
        elif shown and shown.answer == "skip":
            say = "Skipped. It does not become a test. You can come back to it at any time."
        elif top:
            mood = "review"
            say = top["doubts"][0]["why"]
            if top["doubts"][0]["quote"]:
                tips.append(
                    {
                        "text": f"The description says “{top['doubts'][0]['quote']}”.",
                        "why": "Decide whether the words or the code are right.",
                    }
                )
            elif top["outcome"]["how"] == "raised" and top["outcome"]["type"] in ERRORS:
                tips.append(
                    {
                        "text": ERRORS[top["outcome"]["type"]],
                        "why": f"It happens on line {top['line']}." if top["line"] else "",
                    }
                )
        else:
            say = f"All answered. You confirmed {_count(sum(f.answer == 'yes' for f in found), 'result', 'results')} and found {_count(s['bugs'], 'bug', 'bugs')}."
            tips.append(
                {
                    "text": "Check the strength next",
                    "why": "Planted bugs show what the tests still miss.",
                    "go": "strength",
                    "button": "Plant bugs",
                }
            )
        asks = [
            "How do I decide?",
            "What if I do not know the answer?",
            "What happens when I say no?",
            "Why does it ask me questions?",
            "What does this error mean?",
        ]
    elif place == "function" and fn:
        e = session.explored.get(fn.id)
        if e is None or e.problem:
            say = e.problem if e and e.problem else "I have not run this one yet."
            if fn.tip:
                tips.append({"text": fn.tip, "why": "Then it can be tested on its own."})
        else:
            say = f"I called {fn.short} {len(e.trials)} times and found {_count(e.paths, 'way', 'ways')} through it."
            gap = sorted(e.lines - e.seen)
            if gap:
                tips.append(
                    {
                        "text": f"Line {gap[0]} never ran.",
                        "why": "No input I tried reaches it. Try a call of your own, or check whether the line is needed.",
                    }
                )
            if top:
                tips.append({"text": f"{top['call']} is worth a look.", "why": top["doubts"][0]["why"]})
        asks = [
            "What does this function do?",
            "What makes it risky?",
            "How many ways are there through it?",
            "What is a planted bug?",
        ]
    elif place == "changes":
        changes = session.compare()
        different = [c for c in changes if c["state"] == "different"]
        if different:
            mood = "review"
            d = different[0]["differences"][0]
            say = f"{_count(len(different), 'function behaves', 'functions behave')} differently after this change."
            tips.append(
                {
                    "text": f"{d['call']} was {d['before']['text'][:60]} and is now {d['after']['text'][:60]}.",
                    "why": "Ask the author whether that was the plan.",
                }
            )
        else:
            say = "I ran the old and the new code side by side, and found no difference."
        asks = [
            "What changed?",
            "What did not change?",
            "Can I trust that nothing else changed?",
            "How do pull requests work?",
        ]
    elif place == "strength":
        if not session.strengths:
            say = "I will change your code in small ways and see whether the examples notice."
        elif missed:
            say = f"The examples catch {caught} of {caught + missed} planted bugs. {'I have an example for the one they miss.' if missed == 1 else 'I have an example for each one they miss.'}"
            tips.append(
                {
                    "text": "Add the missing examples",
                    "why": "Each one is a real call whose result I already know.",
                    "do": "adopt",
                    "button": "Add them all",
                }
            )
        else:
            mood = "speaking"
            say = f"The examples catch all {caught} planted bugs that make a difference."
        asks = ["What is a planted bug?", "What does the strength number mean?", "Is 100 percent enough?"]
    else:  # ship
        if s["waiting"]:
            say = f"{_count(s['waiting'], 'question is', 'questions are')} still open. Those results are left out of the test file."
            tips.append(
                {
                    "text": "Answer them first",
                    "why": "They are the most useful tests you can have.",
                    "go": "questions",
                    "button": "Answer now",
                }
            )
        elif s["bugs"]:
            say = f"{_count(s['bugs'], 'test will', 'tests will')} fail until the code is fixed. That is what they are for."
        else:
            say = f"{_count(s['tests'], 'example is', 'examples are')} ready. The file needs only pytest, not TestPilot."
        asks = [
            "How do I run these tests?",
            "How do I add it to GitHub?",
            "What should I tell my team?",
            "Can I share this with someone who does not code?",
        ]
    return {"mood": mood, "say": say, "tips": [t for t in tips if t][:3], "asks": asks}


def reply(session: Session | None, question: str, place: str, fid: str | None = None) -> dict[str, Any]:
    """An answer from the work itself. `sure` is False when the question needs the AI."""
    q = question.lower().strip()

    def say(*text: str) -> dict[str, Any]:
        return {"text": [t for t in text if t], "sure": True}

    for _, title, answer in HELP:
        if q.rstrip("?") == title.lower().rstrip("?"):
            return say(answer)
    if session is None:
        words = set(re.findall(r"[a-z]{4,}", q))
        best = max(HELP, key=lambda h: len(words & set(re.findall(r"[a-z]{4,}", h[1].lower()))))
        if len(words & set(re.findall(r"[a-z]{4,}", best[1].lower()))) >= 2:
            return say(best[2])
        return {"text": ["Open some code first. Then I can answer from the work itself."], "sure": False}

    found = session._findings()
    waiting = sorted((f for f in found if f.weight >= 50 and f.answer is None), key=lambda f: -f.weight)
    fn = session.by_id.get(fid) if fid else None
    if fn and place == "questions":
        waiting.sort(key=lambda f: f.function != fn.id)
    if re.search(r"look at first|start with|most important", q):
        if not waiting:
            return say("Nothing is waiting for you.")
        f = waiting[0]
        return say(
            f"{f.call} {'raises' if f.outcome.how == 'raised' else 'gives'} {f.outcome.type if f.outcome.how == 'raised' else f.outcome.value}.",
            f.doubts[0].why,
        )
    if re.search(r"riski|risky|dangerous", q):
        rows = session.outline()["functions"]
        row = next((r for r in rows if fn and r["id"] == fn.id), rows[0] if rows else None)
        return (
            say(
                f"{row['name']} has a risk of {row['risk']['score']} out of 100.",
                f"Why: {', '.join(row['risk']['reasons'])}.",
            )
            if row
            else say("There are no functions here.")
        )
    if re.search(r"skipped|not tested|could not", q):
        out = [e for e in session.explored.values() if e.problem]
        return (
            say(*(f"{e.function.name}: {e.problem} {e.tip or ''}".strip() for e in out[:5]))
            if out
            else say("Nothing was skipped.")
        )
    if re.search(r"how do i decide|not sure|don.t know", q):
        return say(
            "Ask what the person who uses the result expects to see. If you would be embarrassed to show it to a customer, say no.",
            "If you cannot know, skip it. A skipped result does not become a test.",
        )
    if re.search(r"when i say no|if i say no", q):
        return say(
            "You tell me the right result. I write a test for it, and that test fails until the code is fixed.",
            "Then you can ask the AI for a fix, or edit the code yourself and run everything again.",
        )
    if re.search(r"error mean|what does .*error", q):
        kinds = [k for k in ERRORS if k.lower() in q] or [
            f.outcome.type for f in waiting if f.outcome.how == "raised"
        ][:1]
        return (
            say(ERRORS.get(kinds[0], f"{kinds[0]} is an error this code can raise."))
            if kinds
            else say("None of the open questions is about an error.")
        )
    if fn and re.search(r"what does (?:this|it)|function do", q):
        e = session.explored.get(fn.id)
        example = (
            next((f for f in e.findings if not f.doubts and f.outcome.how == "returned"), None) if e else None
        )
        return say(
            fn.doc.split("\n")[0] if fn.doc else f"{fn.short} has no description.",
            f"For example, {example.call} gives {example.outcome.value}." if example else "",
        )
    if fn and re.search(r"ways", q):
        e = session.explored.get(fn.id)
        return (
            say(
                f"I found {_count(e.paths, 'way', 'ways')} through {fn.short}, and {e.coverage:.0%} of its lines ran."
            )
            if e and not e.problem
            else say("It has not run.")
        )
    if re.search(r"100 percent|100%|enough", q):
        return say(
            "It means that every small mistake I planted was noticed. It does not prove the code is right, because I can only plant the kinds of mistakes I know."
        )
    if session.old_project and re.search(r"what changed|changes", q):
        rows2 = [c for c in session.compare() if c["state"] == "different"]
        return (
            say(
                *(
                    f"{c['differences'][0]['call']}: before {c['differences'][0]['before']['text']}, now {c['differences'][0]['after']['text']}."
                    for c in rows2[:4]
                )
            )
            if rows2
            else say("I found no difference.")
        )
    if session.old_project and re.search(r"not change|stayed", q):
        same = [c["name"] for c in session.compare() if c["state"] == "same"]
        return say(
            f"No difference found in {', '.join(same)}."
            if same
            else "Every changed function behaves differently somewhere."
        )
    if session.old_project and re.search(r"trust|nothing else", q):
        tried = sum(c["tried"] for c in session.compare())
        return say(
            f"I compared {tried:,} calls. That is strong evidence, but not a proof, because I cannot try every input."
        )
    if re.search(r"run (?:these|the|my) tests", q):
        return say("Save the file in your project, install pytest, and run: python -m pytest")
    if re.search(r"add (?:it|this) to github|github action", q):
        return say(
            "Copy the workflow from the Ship page into .github/workflows/testpilot.yml. It comments on every pull request with the behavior that changed."
        )
    if re.search(r"tell my team|summary|summari[sz]e", q):
        s = session.summary()
        return say(
            f"We ran the code {sum(len(e.trials) for e in session.explored.values()):,} times. {_count(s['bugs'], 'result was', 'results were')} marked as wrong, {_count(s['waiting'], 'question is', 'questions are')} open, and {_count(s['tests'], 'example is', 'examples are')} ready as tests."
        )
    return {"text": ["I cannot answer that from the work. Try one of the questions below."], "sure": False}


def facts(session: Session, fid: str | None = None) -> list[str]:
    """What the AI may read when someone asks an open question. Each line is one source."""
    out = []
    s = session.summary()
    out.append(
        f"So far: {s['tests']} examples ready as tests, {s['bugs']} marked as wrong, {s['waiting']} questions open."
    )
    order = sorted(
        session.explored.values(),
        key=lambda e: (e.function.id != fid, -max((f.weight for f in e.findings), default=0)),
    )
    for e in order[:10]:
        f = e.function
        out.append(f"Code of {f.name} in {f.path}, line {f.line}:\n{f.source[:2500]}")
        if e.problem:
            out.append(f"{f.name} could not be run. {e.problem} {e.tip or ''}")
            continue
        out.append(
            f"{f.name} was called {len(e.trials)} times. It has {e.paths} ways through it. {e.coverage:.0%} of its lines ran."
        )
        for x in e.findings[:8]:
            result = (
                f"raises {x.outcome.type}: {x.outcome.message}"
                if x.outcome.how == "raised"
                else f"gives {x.outcome.value}"
            )
            said = {
                "yes": " A person said this is right.",
                "no": f" A person said this is wrong, and it should be {x.expected}.",
            }.get(x.answer or "", "")
            out.append(f"{x.call} {result}.{' ' + x.doubts[0].why if x.doubts else ''}{said}"[:900])
    for c in session.compare()[:8]:
        for d in c["differences"][:3]:
            out.append(
                f"Changed: {d['call']} was {d['before']['text']} and is now {d['after']['text']}."[:600]
            )
    return out[:60]
