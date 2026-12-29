"""Run the old and the new version of a change on the same inputs, and show where they differ."""

from __future__ import annotations

from dataclasses import dataclass, field

from .explore import Exploration, explore
from .labels import call_text, label
from .model import Case, Function, Outcome
from .sandbox import Caller, LoadError, Project


@dataclass
class Difference:
    id: str
    label: str
    call: str
    case: Case
    before: Outcome
    after: Outcome
    count: int = 1  # how many inputs changed in this same way


@dataclass
class Comparison:
    function: str
    state: str  # added, removed, same, different, unknown
    tried: int = 0
    changed: int = 0
    reached_by: str = ""  # set when only a function it uses was edited
    differences: list[Difference] = field(default_factory=list)
    note: str = ""


def touched(old: list[Function], new: list[Function]) -> dict[str, str]:
    """Functions whose own code changed, and functions that use one of those. The value says which."""
    before = {f.id: f.source for f in old}
    out = {f.id: "" for f in new if before.get(f.id) != f.source}
    names = {f.short for f in new if f.id in out}
    names |= {f.short for f in old if f.id not in {n.id for n in new}}
    for _ in range(3):
        for f in new:
            if f.id in out:
                continue
            used = next((c.split(".")[-1] for c in f.calls if c.split(".")[-1] in names), None)
            if used:
                out[f.id] = used
                names.add(f.short)
    return out


def compare(
    old_project: Project,
    new_project: Project,
    old: list[Function],
    new: list[Function],
    explored: dict[str, Exploration],
) -> list[Comparison]:
    before = {f.id: f for f in old}
    out = []
    for fid, through in touched(old, new).items():
        fn = next(f for f in new if f.id == fid)
        if fid not in before:
            out.append(Comparison(fid, "added"))
            continue
        out.append(_one(old_project, new_project, before[fid], fn, explored.get(fid), old, through))
    present = {f.id for f in new}
    out += [Comparison(f.id, "removed") for f in old if f.id not in present]
    order = {"different": 0, "unknown": 1, "added": 2, "removed": 3, "same": 4}
    return sorted(out, key=lambda c: (order[c.state], bool(c.reached_by), -c.changed))


def _one(
    old_project: Project,
    new_project: Project,
    was: Function,
    fn: Function,
    e: Exploration | None,
    old: list[Function],
    through: str,
) -> Comparison:
    c = Comparison(fn.id, "same", reached_by=through)
    if e is None or e.problem:
        c.state, c.note = "unknown", (e.problem if e and e.problem else "It could not be run.")
        return c
    names, had = [p.name for p in fn.params], [p.name for p in was.params]
    if names != had:
        gone, added = [n for n in had if n not in names], [n for n in names if n not in had]
        c.note = " ".join(
            filter(
                None,
                [
                    f"New parameter: {', '.join(added)}." if added else "",
                    f"Parameter gone: {', '.join(gone)}." if gone else "",
                ],
            )
        )
    try:
        first, second = Caller(old_project, was), Caller(new_project, fn)
    except LoadError as error:
        c.state, c.note = "unknown", str(error)
        return c
    # Inputs found by exploring the old code matter too, since its limits may be gone from the new code.
    cases = {t.case.key: (t.case, t.rank) for t in e.trials}
    for t in explore(old_project, was, old, budget=200).trials:
        cases.setdefault(t.case.key, (t.case, t.rank))
    groups: dict[tuple[object, ...], Difference] = {}
    for case, _ in sorted(cases.values(), key=lambda x: x[1]):
        given = {n for n, _ in case.args}
        if not given <= set(names) or not given <= set(had):
            continue
        a, b = first(case), second(case)
        if (a.how == "stopped" and a.type != "TooLong") or (b.how == "stopped" and b.type != "TooLong"):
            continue
        c.tried += 1
        if a.same_as(b):
            continue
        c.changed += 1
        key = (a.how, a.type, b.how, b.type, a.path, b.path)
        if key in groups:
            groups[key].count += 1
        else:
            groups[key] = Difference(
                f"{fn.id}|{case.key}", label(fn, case, b), call_text(fn, case), case, a, b
            )
    if c.changed:
        c.state = "different"
    c.differences = _merge(list(groups.values()))
    return c


def _merge(found: list[Difference]) -> list[Difference]:
    """Changes that end the same way, or that share what is special about the input, are one change."""
    out: list[Difference] = []
    for d in found:
        notes = set(d.label.split(" and "))
        for other in out:
            same_end = (d.before.how, d.after.how, d.after.type if d.after.how == "raised" else "") == (
                other.before.how,
                other.after.how,
                other.after.type if other.after.how == "raised" else "",
            )
            shared = {
                n
                for n in notes & set(other.label.split(" and "))
                if " at " in n
                or " just " in n
                or n.startswith(("empty", "blank", "no ", "negative", "unknown"))
            }
            if same_end and (shared or "raised" in (d.before.how, d.after.how)):
                other.count += d.count
                break
        else:
            out.append(d)
    return out[:6]
