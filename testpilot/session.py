"""One piece of work from start to finish. The website, the command line and the GitHub Action all use this."""

from __future__ import annotations

import ast
import builtins
from typing import Any

from . import brief
from .check import run_pytest
from .compare import Comparison, compare, touched
from .doubts import Watch, judge
from .envelope import envelope
from .explore import BUDGET, Exploration, _constants_of, explore, finding_id
from .inputs import Supply, from_call
from .labels import call_text, label
from .model import Case, Doubt, Finding, Function, Outcome
from .reader import Module, read_module, share_hints
from .report import comment
from .risk import risk
from .sandbox import Caller, LoadError, Project
from .strength import Strength, measure
from .writer import summary, test_path, usable, write

ASKS = 50  # a doubt this heavy becomes a question; lighter ones are only noted


def read_all(files: dict[str, str]) -> tuple[list[Module], list[Function]]:
    modules: list[Module] = []
    known: dict[str, Any] = {}
    paths = sorted(p for p in files if p.endswith(".py"))
    for _ in range(2):  # Twice, so that files can use each other's classes in any order.
        modules = []
        for p in paths:
            m = read_module(p, files[p], known)
            known |= m.classes
            modules.append(m)
    functions = [f for m in modules for f in m.functions]
    share_hints(functions)
    return modules, functions


def is_test_file(path: str) -> bool:
    name = path.split("/")[-1]
    return (
        name.startswith("test_")
        or name.endswith("_test.py")
        or name == "conftest.py"
        or "/tests/" in f"/{path}"
    )


class Session:
    def __init__(
        self, files: dict[str, str], before: dict[str, str] | None = None, focus: list[str] | None = None
    ) -> None:
        self.answers: dict[str, dict[str, str]] = {}
        self.adopted: dict[str, list[dict[str, Any]]] = {}
        self.old_files = before
        self.too_slow: set[str] = set()  # functions the website had to stop, because Python itself hung
        self.focus = focus  # only these files are explored; the others are there to be imported
        self._read(files)

    def _read(self, files: dict[str, str]) -> None:
        self.files = dict(files)
        code = {p: s for p, s in files.items() if p.endswith(".py") and not is_test_file(p)}
        self.project = Project(code)
        self.modules, self.functions = read_all(code)
        self.by_id = {f.id: f for f in self.functions}
        self.explored: dict[str, Exploration] = {}
        self.strengths: dict[str, Strength] = {}
        self.changes: list[Comparison] | None = None
        self.old_project = (
            Project({p: s for p, s in (self.old_files or {}).items() if not is_test_file(p)})
            if self.old_files is not None
            else None
        )
        self.old_functions = read_all(self.old_project.files)[1] if self.old_project else []
        self.touched = touched(self.old_functions, self.functions) if self.old_project else {}

    # Reading

    def outline(self) -> dict[str, Any]:
        """Everything that can be said without running the code."""
        shown = [f for f in self.functions if self._shown(f)]
        rows: list[dict[str, Any]] = []
        for f in shown:
            own = f.id in self.touched and not self.touched[f.id]
            rows.append(
                {
                    "id": f.id,
                    "path": f.path,
                    "name": f.name,
                    "module": f.module,
                    "line": f.line,
                    "end": f.end,
                    "source": f.source,
                    "doc": f.doc,
                    "params": [p.name for p in f.params],
                    "private": f.private,
                    "decisions": f.complexity - 1,
                    "risk": risk(f, self.functions, own),
                    "skip": f.skip,
                    "tip": f.tip,
                    "touched": f.id in self.touched,
                    "through": self.touched.get(f.id, ""),
                }
            )
        rows.sort(
            key=lambda r: (
                bool(r["skip"]),
                not (r["touched"] and not r["through"]),
                -r["risk"]["score"],
                r["path"],
                r["line"],
            )
        )
        return {
            "functions": rows,
            "errors": [{"path": m.path, "why": m.error} for m in self.modules if m.error],
            "request": self.old_files is not None,
        }

    def _shown(self, f: Function) -> bool:
        if self.focus and f.path not in self.focus:
            return False
        if self.old_project:
            return f.id in self.touched
        return not f.private or not any(not g.private for g in self.functions)

    # Exploring

    def explore(self, fid: str, budget: int = BUDGET) -> dict[str, Any]:
        fn = self.by_id[fid]
        e = self.explored.get(fid)
        if e is None:
            if fid in self.too_slow:
                fn.skip = "It kept the engine busy for too long, so it was stopped."
                fn.tip = "Look for a loop or a calculation that grows very quickly."
            e = self.explored[fid] = explore(self.project, fn, self.functions, budget)
            self._adopt_again(e)
            for f in e.findings:
                self._recall(f)
        return self._exploration(e)

    def _recall(self, f: Finding) -> None:
        said = self.answers.get(f.id)
        if said:
            f.answer, f.expected = said["answer"], said.get("expected", "")  # type: ignore[assignment]

    def _adopt_again(self, e: Exploration) -> None:
        """Examples that a person added stay, also after the code was edited."""
        have = {f.id for f in e.findings}
        wanted = [self._case(x) for x in self.adopted.get(e.function.id, [])]
        if e.problem or not wanted:
            return
        call = Caller(self.project, e.function)
        watch = Watch(self.project, e.function, call, e.trials, self.functions)
        for case in wanted:
            if finding_id(e.function, case) not in have:
                e.findings.append(self._finding(e.function, case, call(case), watch))

    @staticmethod
    def _case(x: dict[str, Any]) -> Case:
        return Case(tuple((a, b) for a, b in x["args"]), tuple((a, b) for a, b in x["make"]))

    @staticmethod
    def _finding(fn: Function, case: Case, o: Outcome, watch: Watch) -> Finding:
        return Finding(
            finding_id(fn, case),
            fn.id,
            label(fn, case, o),
            case,
            call_text(fn, case),
            o,
            judge(watch, case, o),
        )

    def _exploration(self, e: Exploration) -> dict[str, Any]:
        return {
            "id": e.function.id,
            "problem": e.problem,
            "tip": e.tip,
            "tried": len(e.trials),
            "paths": e.paths,
            "coverage": round(e.coverage, 3),
            "lines": sorted(e.lines),
            "seen": sorted(e.seen & e.lines),
            "findings": [self._show(f) for f in e.findings],
        }

    def _show(self, f: Finding) -> dict[str, Any]:
        return {
            "id": f.id,
            "function": f.function,
            "label": f.label,
            "call": f.call,
            "outcome": show_outcome(f.outcome),
            "doubts": [
                {"rule": d.rule, "weight": d.weight, "why": d.why, "quote": d.quote, "expected": d.expected}
                for d in f.doubts
            ],
            "asks": f.weight >= ASKS,
            "weight": f.weight,
            "answer": f.answer,
            "expected": f.expected,
            "usable": usable(f),
            "line": f.outcome.line,
            "lines": sorted(f.outcome.lines),
        }

    def envelope(self, fid: str) -> dict[str, Any] | None:
        fn = self.by_id[fid]
        if fn.skip:
            return None
        try:
            return envelope(Caller(self.project, fn), fn, Supply(fn, []), _constants_of(fn))
        except LoadError:
            return None

    # Deciding

    def _find(self, finding: str) -> Finding:
        for e in self.explored.values():
            for f in e.findings:
                if f.id == finding:
                    return f
        raise KeyError(finding)

    def answer(self, finding: str, answer: str | None, expected: str = "") -> dict[str, Any]:
        """Record yes, no or skip. A no needs the right result, or the error it should raise."""
        f = self._find(finding)
        expected = expected.strip()
        if answer == "no":
            problem = self.check_expected(f.function, expected)
            if problem:
                return {"error": problem}
            if expected == f.outcome.value and f.outcome.how == "returned":
                return {"error": "That is what it gives now. If it is right, choose yes."}
        if answer is None:
            self.answers.pop(finding, None)
        else:
            self.answers[finding] = {"answer": answer, "expected": expected if answer == "no" else ""}
        f.answer, f.expected = answer, expected if answer == "no" else ""  # type: ignore[assignment]
        return {"finding": self._show(f), "summary": self.summary()}

    def check_expected(self, fid: str, text: str) -> str:
        """An empty string when the text is a value or an error Python knows."""
        if not text:
            return "Say what the right result is."
        if text.startswith("raises "):
            name = text.removeprefix("raises ").strip()
            known = getattr(builtins, name, None)
            if known is None:
                try:
                    known = getattr(self.project.load(self.by_id[fid].path), name, None)
                except LoadError:
                    known = None
            return (
                ""
                if isinstance(known, type) and issubclass(known, BaseException)
                else f"Python has no error called {name}."
            )
        try:
            tree = ast.parse(text, mode="eval")
        except SyntaxError:
            return "Write it as Python would, such as 12.5, True or 'text' with quotes."
        allowed = (
            ast.Expression,
            ast.Constant,
            ast.List,
            ast.Tuple,
            ast.Dict,
            ast.Set,
            ast.UnaryOp,
            ast.USub,
            ast.UAdd,
            ast.Load,
            ast.Call,
            ast.Name,
            ast.keyword,
            ast.Attribute,
        )
        if not all(isinstance(n, allowed) for n in ast.walk(tree)):
            return "Use a plain value here, not a calculation."
        try:
            Caller(self.project, self.by_id[fid]).value(text)
        except NameError as e:
            return f"{str(e)[:1].upper()}{str(e)[1:]}. Text needs quotes, such as 'text'."
        except Exception as e:
            return f"Python could not read that value: {e}."
        return ""

    def try_call(self, fid: str, text: str) -> dict[str, Any]:
        """Run a call that a person typed, and keep it as an example."""
        fn = self.by_id[fid]
        case = from_call(fn, text.strip())
        if case is None:
            return {"error": f"Write one call to {fn.short}, such as {call_text(fn, self._ordinary(fn))}."}
        e = self.explored[fid]
        try:
            call = Caller(self.project, fn)
            o = call(case)
        except LoadError as error:
            return {"error": str(error)}
        if o.how == "stopped" and not o.type:
            return {"error": o.message}
        f = next((x for x in e.findings if x.id == finding_id(fn, case)), None)
        if f is None:
            f = self._finding(fn, case, o, Watch(self.project, fn, call, e.trials, self.functions))
            e.findings.append(f)
            self._keep(f)
        return {"finding": self._show(f), "exploration": self._exploration(e)}

    def consider(self, fid: str, ideas: list[dict[str, Any]]) -> dict[str, Any]:
        """Run calls that an AI suggested. Its opinion only counts as a question, never as an answer."""
        fn, e = self.by_id[fid], self.explored[fid]
        if e.problem:
            return {"added": [], "exploration": self._exploration(e)}
        call = Caller(self.project, fn)
        watch = Watch(self.project, fn, call, e.trials, self.functions)
        added = []
        for idea in ideas[:8]:
            case = from_call(fn, str(idea.get("call", "")))
            expected = str(idea.get("expected", "")).strip()
            if case is None or self.check_expected(fid, expected):
                continue
            o = call(case)
            if o.how == "stopped":
                continue
            f = next((x for x in e.findings if x.id == finding_id(fn, case)), None)
            if f is None:
                f = self._finding(fn, case, o, watch)
                e.findings.append(f)
                self._keep(f)
            probe = Finding(f.id, fid, f.label, case, f.call, o, [], "no", expected)
            if f.answer is None and not self._meets(call, probe, o):
                why = str(idea.get("why", "")).strip()[:200] or "The description suggests another result."
                f.doubts = [
                    Doubt("meaning", 91, why, quote=str(idea.get("quote", ""))[:200], expected=expected),
                    *f.doubts,
                ]
                added.append(f.id)
            elif f.answer is None and not f.doubts:
                added.append(f.id)
        e.findings.sort(key=lambda x: -x.weight)
        return {"added": added, "exploration": self._exploration(e)}

    def _ordinary(self, fn: Function) -> Case:
        return next(iter(Supply(fn, []).cases()))

    def _keep(self, f: Finding) -> None:
        rows = self.adopted.setdefault(f.function, [])
        rows.append({"args": [list(x) for x in f.case.args], "make": [list(x) for x in f.case.make]})

    # Proving

    def strength(self, fid: str) -> dict[str, Any]:
        self.explore(fid)
        s = self.strengths[fid] = measure(self.project, self.explored[fid], self.functions)
        return self._strength(s)

    def _strength(self, s: Strength) -> dict[str, Any]:
        return {
            "function": s.function,
            "caught": s.caught,
            "missed": s.missed,
            "harmless": s.harmless,
            "plants": [
                {
                    "id": p.id,
                    "line": p.line,
                    "before": p.before,
                    "after": p.after,
                    "what": p.what,
                    "state": p.state,
                    "by": p.by,
                    "cure": self._show(p.cure) if p.cure else None,
                }
                for p in s.plants
            ],
        }

    def adopt(self, fid: str, plant: str | None = None) -> dict[str, Any]:
        """Add the example that would catch a missed bug, or all of them."""
        e, s = self.explored[fid], self.strengths[fid]
        have = {f.id for f in e.findings}
        for p in s.plants:
            if p.cure and p.state == "missed" and (plant is None or p.id == plant) and p.cure.id not in have:
                have.add(p.cure.id)
                e.findings.append(p.cure)
                self._keep(p.cure)
        return {"exploration": self._exploration(e), "strength": self.strength(fid)}

    # Comparing

    def compare(self) -> list[dict[str, Any]]:
        if not self.old_project:
            return []
        was = {f.id: f.source for f in self.old_functions}
        now = {f.id: f.source for f in self.functions}
        if self.changes is None:
            for fid in self.touched:
                if not self.focus or self.by_id[fid].path in self.focus:
                    self.explore(fid)
            self.changes = compare(
                self.old_project, self.project, self.old_functions, self.functions, self.explored
            )
        return [
            {
                "function": c.function,
                "name": c.function.split(":")[-1],
                "state": c.state,
                "tried": c.tried,
                "changed": c.changed,
                "reached_by": c.reached_by,
                "note": c.note,
                "old": was.get(c.function, ""),
                "new": now.get(c.function, ""),
                "differences": [
                    {
                        "id": d.id,
                        "label": d.label,
                        "call": d.call,
                        "count": d.count,
                        "before": show_outcome(d.before),
                        "after": show_outcome(d.after),
                    }
                    for d in c.differences
                ],
            }
            for c in self.changes
        ]

    # Finishing

    def _findings(self) -> list[Finding]:
        return [f for e in self.explored.values() for f in e.findings]

    def summary(self) -> dict[str, int]:
        found = self._findings()
        out = summary(found)
        out["waiting"] = sum(f.weight >= ASKS and f.answer is None for f in found)
        return out

    def tests(self) -> dict[str, str]:
        found = [self._settled(f) for f in self._findings()]
        out = {}
        for m in self.modules:
            text = write(m.path, m.name, self.functions, found)
            if text:
                out[test_path(m.path)] = text
        return out

    @staticmethod
    def _settled(f: Finding) -> Finding:
        """Light doubts do not hold a test back. Only questions wait for an answer."""
        if f.answer is None and f.weight < ASKS:
            return Finding(f.id, f.function, f.label, f.case, f.call, f.outcome, [])
        return f

    def check(self) -> dict[str, Any]:
        return run_pytest(self.project.files, self.tests())

    def overview(self) -> dict[str, Any]:
        done = [e for e in self.explored.values() if not e.problem]
        return {
            "functions": self.outline()["functions"],
            "changes": self.compare(),
            "findings": [self._show(f) for f in self._findings()],
            "tried": sum(len(e.trials) for e in done),
            "explored": len(done),
            "skipped": len(self.explored) - len(done),
            "strength": {
                k: sum(getattr(s, k) for s in self.strengths.values())
                for k in ("caught", "missed", "harmless")
            },
            "summary": self.summary(),
        }

    def comment(self) -> str:
        return comment(self.overview())

    def message(self, finding: str) -> str:
        """One question in plain words, for a colleague who knows the rule."""
        return brief.message(self, finding)

    def report(self, title: str) -> str:
        """Everything in plain words, as a page to print or send."""
        return brief.report(self, title)

    # Changing the code

    def update(self, path: str, source: str) -> dict[str, Any]:
        """Replace one file. Answers stay, because they belong to a call and not to a version of the code."""
        try:
            ast.parse(source)
        except SyntaxError as e:
            return {"error": f"Python cannot read this{f' on line {e.lineno}' if e.lineno else ''}: {e.msg}."}
        self._read({**self.files, path: source})
        return {"outline": self.outline()}

    def with_function(self, fid: str, new_source: str) -> tuple[str, str]:
        """The file with one function replaced. Returns the text and a problem, one of them empty."""
        fn = self.by_id[fid]
        lines = self.project.files[fn.path].split("\n")
        old = lines[fn.line - 1 : fn.end]
        indent = old[0][: len(old[0]) - len(old[0].lstrip())]
        try:
            tree = ast.parse(new_source.strip("\n"))
        except SyntaxError as e:
            return "", f"Python cannot read the new version: {e.msg}."
        if (
            len(tree.body) != 1
            or not isinstance(tree.body[0], ast.FunctionDef | ast.AsyncFunctionDef)
            or tree.body[0].name != fn.short
        ):
            return "", "The new version is not a single function with the same name."
        new = [indent + x if x.strip() else x for x in new_source.strip("\n").split("\n")]
        return "\n".join([*lines[: fn.line - 1], *new, *lines[fn.end :]]), ""

    def try_fix(self, fid: str, new_source: str) -> dict[str, Any]:
        """Run every settled example against a new version of a function, without keeping it."""
        text, problem = self.with_function(fid, new_source)
        if problem:
            return {"error": problem}
        fn = self.by_id[fid]
        project = Project({**self.project.files, fn.path: text})
        after = next((f for f in read_all(project.files)[1] if f.id == fid), None)
        try:
            call = Caller(project, after or fn)
        except LoadError as e:
            return {"error": str(e)}
        rows = []
        for f in self.explored[fid].findings:
            s = self._settled(f)
            if not usable(s):
                continue
            o = call(f.case)
            rows.append(
                {
                    "id": f.id,
                    "call": f.call,
                    "label": f.label,
                    "was_wrong": f.answer == "no",
                    "passes": self._meets(call, f, o),
                    "now": show_outcome(o),
                    "expected": f.expected or show_outcome(f.outcome)["text"],
                }
            )
        return {
            "rows": rows,
            "ok": bool(rows) and all(r["passes"] for r in rows),
            "file": text,
            "path": fn.path,
        }

    @staticmethod
    def _meets(call: Caller, f: Finding, o: Outcome) -> bool:
        if f.answer != "no":
            return o.same_as(f.outcome)
        if f.expected.startswith("raises "):
            return o.how == "raised" and o.type == f.expected.removeprefix("raises ").strip()
        if o.how != "returned":
            return False
        try:
            want, got = call.value(f.expected), call.value(o.value)
        except Exception:
            return False
        if isinstance(want, int | float) and isinstance(got, int | float):
            return abs(want - got) <= 1e-9 * max(1.0, abs(want))
        return bool(want == got)

    def save(self) -> dict[str, Any]:
        return {"answers": self.answers, "adopted": self.adopted}

    def restore(self, saved: dict[str, Any]) -> None:
        self.answers = dict(saved.get("answers", {}))
        self.adopted = {k: list(v) for k, v in saved.get("adopted", {}).items()}


def show_outcome(o: Outcome) -> dict[str, Any]:
    text = (
        o.value
        if o.how == "returned"
        else f"{o.type}: {o.message}"
        if o.how == "raised" and o.message
        else o.type
        if o.how == "raised"
        else o.message
    )
    return {
        "how": o.how,
        "text": text,
        "type": o.type,
        "message": o.message,
        "on_purpose": o.on_purpose,
        "exact": o.exact,
        "printed": o.printed,
        "changed": o.changed,
        "after": o.after,
        "line": o.line,
    }
