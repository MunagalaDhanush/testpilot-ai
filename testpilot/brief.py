"""The results in plain words, for people who know the rules but do not read code."""

from __future__ import annotations

import ast
import re
from html import escape
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .model import Finding, Function, Outcome
    from .session import Session


def _name(text: str) -> str:
    words = re.sub(r"[_.]+", " ", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", text)).strip().lower()
    return words[:1].upper() + words[1:]


def _value(text: str) -> str:
    try:
        value = ast.literal_eval(text)
    except (ValueError, SyntaxError, MemoryError, RecursionError):
        return text
    if value is None:
        return "nothing"
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, str):
        return f"“{value}”" if value.strip() else "an empty text"
    if isinstance(value, int | float):
        return f"{value:,.10g}" if abs(value) < 1e9 else text
    if isinstance(value, list | tuple | dict) and not value:
        return "an empty list"
    if isinstance(value, list | tuple) and all(isinstance(v, int | float | str) for v in value):
        return ", ".join(_value(repr(v)) for v in value)
    return text


def reason(f: Finding) -> str:
    """Why it stands out, without words that only programmers know."""
    if f.outcome.how == "raised" and not f.outcome.on_purpose:
        return "The software has no rule for this case."
    if f.outcome.how == "stopped":
        return "The software gets stuck in this case."
    why = f.doubts[0].why.replace("The description", "The rule").replace("the code", "the software")
    return re.sub(r"\b(\d+\.\d+)\b", lambda m: _value(m[1]), why)


def situation(f: Finding) -> str:
    """The values of one call, such as: when total is 50.0 and member is no."""
    parts = [f"{_name(n).lower()} is {_value(v)}" for n, v in f.case.args]
    if not parts:
        return "without any values"
    return "when " + (", ".join(parts[:-1]) + " and " + parts[-1] if len(parts) > 1 else parts[0])


def result(o: Outcome) -> str:
    if o.how == "stopped":
        return "it never finishes"
    if o.how == "raised":
        return (
            f"it refuses, and says “{o.message}”" if o.on_purpose and o.message else "it stops with an error"
        )
    return f"the result is {_value(o.value)}"


def _right(expected: str) -> str:
    return "it should be refused" if expected.startswith("raises ") else f"it should be {_value(expected)}"


def message(session: Session, finding: str) -> str:
    """One question, ready to send to a colleague."""
    f = session._find(finding)
    fn = session.by_id[f.function]
    rule = fn.doc.strip().split("\n\n")[0].replace("\n", " ")
    lines = [f"Hi, a quick question about a rule in our software: {_name(fn.name).lower()}.", ""]
    if rule:
        lines += [f"What it is meant to do: {rule}", ""]
    lines += [f"Right now, {situation(f)}, {result(f.outcome)}."]
    if f.doubts:
        lines.append(f"Why I am asking: {reason(f)}")
    return "\n".join([*lines, "", "Is that right? If not, what should happen?"])


STYLE = """
:root{color-scheme:light}*{box-sizing:border-box}
body{margin:0;background:#edf1ee;color:#16211e;font:16px/1.6 system-ui,-apple-system,'Segoe UI',sans-serif}
main{max-width:820px;margin:0 auto;padding:44px 40px;background:#fff}
h1{font-size:31px;line-height:1.2;margin:0 0 6px;letter-spacing:-.02em}h2{font-size:21px;margin:40px 0 4px}
h3{font-size:16.5px;margin:0}p{margin:6px 0}.soft{color:#4f5e58}
.lead{font-size:19px;margin:18px 0 0;padding-left:16px;border-left:5px solid #ff5a1f}
article{border:1px solid #d5ded9;border-radius:8px;padding:16px 18px;margin:14px 0;break-inside:avoid}
.why{color:#ad3605}.answer{display:flex;flex-wrap:wrap;gap:8px 26px;margin-top:12px;padding-top:12px;border-top:1px solid #d5ded9}
.box{display:inline-block;width:15px;height:15px;border:1.5px solid #16211e;border-radius:3px;margin-right:8px;vertical-align:-2px}
.line{flex:1;min-width:200px;border-bottom:1px solid #4f5e58}
table{width:100%;border-collapse:collapse;margin-top:10px}th,td{text-align:left;vertical-align:top;padding:9px 10px 9px 0;border-bottom:1px solid #d5ded9}
footer{margin-top:44px;padding-top:16px;border-top:1px solid #d5ded9;font-size:13.5px;color:#4f5e58}
@media print{body{background:#fff}main{max-width:none;padding:0}}@media(max-width:600px){main{padding:26px 18px}}
"""


def _many(n: int, one: str, more: str = "") -> str:
    return f"{n:,} {one if n == 1 else more or one + 's'}"


def report(session: Session, title: str) -> str:
    """A page to print or send. It holds no scripts and loads nothing."""
    from .session import ASKS

    found = sorted(session._findings(), key=lambda f: -f.weight)
    waiting = [f for f in found if f.weight >= ASKS and f.answer is None]
    bugs = [f for f in found if f.answer == "no"]
    agreed = [f for f in found if f.answer == "yes"]
    data = session.overview()
    changed = [c for c in data["changes"] if c["state"] == "different"]
    skipped = [e for e in session.explored.values() if e.problem]
    caught, missed = data["strength"]["caught"], data["strength"]["missed"]
    e = escape

    def head(f: Finding) -> str:
        fn: Function = session.by_id[f.function]
        rule = fn.doc.strip().split("\n\n")[0].replace("\n", " ")
        return f"<h3>{e(_name(fn.name))}</h3>" + (f'<p class="soft">{e(rule)}</p>' if rule else "")

    lead = [
        f"{_many(data['explored'], 'rule')} in the code {'was' if data['explored'] == 1 else 'were'} tried in {_many(data['tried'], 'situation')}."
    ]
    if waiting:
        lead.append(
            f"{_many(len(waiting), 'result')} {'needs' if len(waiting) == 1 else 'need'} a decision from someone who knows the rule."
        )
    if bugs:
        lead.append(f"{_many(len(bugs), 'mistake')} {'was' if len(bugs) == 1 else 'were'} confirmed.")
    if not waiting and not bugs:
        lead.append("Nothing is waiting for a decision.")
    out = [f"<h1>{e(title)}</h1>", '<p class="soft">What the software does, in plain words</p>']
    out.append(f'<p class="lead">{e(" ".join(lead))}</p>')
    if waiting:
        out.append(
            '<h2>Please decide</h2><p class="soft">Each of these is what the software does today. Is it right?</p>'
        )
        for f in waiting:
            said = f"{situation(f)}, {result(f.outcome)}."
            why = f'<p class="why">{e(reason(f))}</p>' if f.doubts else ""
            out.append(
                f"<article>{head(f)}<p><strong>{e(said[:1].upper() + said[1:])}</strong></p>{why}"
                '<div class="answer"><span><i class="box"></i>Yes, that is right</span><span><i class="box"></i>No, it should be</span><span class="line"></span></div></article>'
            )
    if bugs:
        out.append("<h2>Confirmed mistakes</h2>")
        for f in bugs:
            said = f"{situation(f)}, {result(f.outcome)}, but {_right(f.expected)}."
            out.append(
                f"<article>{head(f)}<p><strong>{e(said[:1].upper() + said[1:])}</strong></p></article>"
            )
    if changed:
        out.append(
            '<h2>What the update changes</h2><p class="soft">The old and the new version ran in the same situations.</p>'
        )
        for c in changed:
            rows = "".join(
                f"<tr><td>{e(d['call'])}</td><td>{e(d['before']['text'])}</td><td>{e(d['after']['text'])}</td></tr>"
                for d in c["differences"][:4]
            )
            out.append(
                f"<article><h3>{e(_name(c['name']))}</h3><p class='soft'>{c['changed']:,} of {_many(c['tried'], 'situation')} now {'has' if c['changed'] == 1 else 'have'} another result.</p><table><tr><th>Situation</th><th>Before</th><th>Now</th></tr>{rows}</table></article>"
            )
    if agreed:
        out.append("<h2>Confirmed as right</h2><ul>")
        out += [
            f"<li>{e(_name(session.by_id[f.function].name))}: {e(situation(f))}, {e(result(f.outcome))}.</li>"
            for f in agreed
        ]
        out.append("</ul>")
    out.append("<h2>How well is it protected?</h2>")
    if caught + missed:
        out.append(
            f"<p>We made {_many(caught + missed, 'small mistake')} in the code on purpose, one at a time. The automatic checks noticed {caught:,} of them.</p>"
        )
    else:
        out.append("<p>This was not measured yet.</p>")
    if skipped:
        out.append(
            f"<p>{_many(len(skipped), 'part')} of the code could not be tried on {'its' if len(skipped) == 1 else 'their'} own: {e(', '.join(_name(x.function.name).lower() for x in skipped[:12]))}.</p>"
        )
    out.append(
        "<footer>Made with TestPilot. It reports what the software does and cannot know what was meant. Trying many situations is evidence, not a guarantee.</footer>"
    )
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{e(title)}</title><style>{STYLE}</style></head><body><main>{''.join(out)}</main></body></html>"
    )
