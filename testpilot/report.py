"""Write the results as a comment for a pull request."""

from __future__ import annotations

from typing import Any


def _cell(text: str) -> str:
    text = text if len(text) <= 90 else text[:87] + "..."
    return "`" + text.replace("|", "\\|").replace("`", "'").replace("\n", " ") + "`"


def comment(data: dict[str, Any]) -> str:
    """`data` is what Session.overview() returns."""
    functions = {f["id"]: f for f in data["functions"]}
    lines = ["## TestPilot", ""]
    different = [c for c in data["changes"] if c["state"] == "different"]
    same = [c for c in data["changes"] if c["state"] == "same"]
    waiting = [f for f in data["findings"] if f["asks"] and not f["answer"]]
    bugs = [f for f in data["findings"] if f["answer"] == "no"]
    if data["changes"]:
        if different:
            lines += [
                f"**{len(different)} {'function behaves' if len(different) == 1 else 'functions behave'} differently after this change.** The old and the new code ran on the same inputs.",
                "",
            ]
            lines += ["| Call | Before | After |", "|---|---|---|"]
            for c in different:
                for d in c["differences"][:3]:
                    lines.append(
                        f"| {_cell(d['call'])} | {_cell(d['before']['text'])} | {_cell(d['after']['text'])} |"
                    )
            lines.append("")
        if same:
            names = ", ".join(
                f"`{functions[c['function']]['name'] if c['function'] in functions else c['function'].split(':')[-1]}`"
                for c in same[:8]
            )
            lines += [f"No difference found in {names}.", ""]
    if bugs:
        lines += ["### Marked as wrong", ""]
        lines += [
            f"- {_cell(f['call'])} {'raises' if f['outcome']['how'] == 'raised' else 'gives'} {_cell(f['outcome']['text'])}. It should {'raise ' + _cell(f['expected'].removeprefix('raises ')) if f['expected'].startswith('raises ') else 'give ' + _cell(f['expected'])}."
            for f in bugs
        ]
        lines.append("")
    if waiting:
        lines += [
            f"### {len(waiting)} {'question' if len(waiting) == 1 else 'questions'} for a person",
            "",
            "| Is this right? | Result | Why it is worth a look |",
            "|---|---|---|",
        ]
        lines += [
            f"| {_cell(f['call'])} | {_cell(f['outcome']['text'])} | {f['doubts'][0]['why']} |"
            for f in waiting[:12]
        ]
        if len(waiting) > 12:
            lines += ["", f"And {len(waiting) - 12} more."]
        lines.append("")
    strength = data["strength"]
    counted = strength["caught"] + strength["missed"]
    facts = [
        f"{data['tried']:,} calls on {data['explored']} {'function' if data['explored'] == 1 else 'functions'}"
    ]
    if counted:
        facts.append(f"the examples catch {strength['caught']} of {counted} planted bugs")
    if data["skipped"]:
        facts.append(f"{data['skipped']} could not be run on their own")
    lines += [
        "<sub>"
        + ", ".join(facts)
        + ". TestPilot reports what the code does. It cannot know what you meant.</sub>",
        "",
    ]
    return "\n".join(lines)
