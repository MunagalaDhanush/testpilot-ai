"""The command line: `testpilot check`, `testpilot ask`, `testpilot pr`."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .samples import SAMPLES, sample
from .session import Session, is_test_file

SKIP = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    "build",
    "dist",
    "site-packages",
    ".tox",
    ".mypy_cache",
}
MOST_FILES = 1500


def color(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m" if sys.stdout.isatty() else text


def gather(root: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for p in sorted(root.rglob("*.py")):
        if SKIP & set(p.relative_to(root).parts) or len(out) >= MOST_FILES:
            continue
        try:
            out[p.relative_to(root).as_posix()] = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
    return out


def root_of(paths: list[Path]) -> Path:
    """The folder with the project file or the git folder, so that imports resolve."""
    start = (paths[0] if paths[0].is_dir() else paths[0].parent).resolve()
    for folder in (start, *start.parents):
        if (
            (folder / "pyproject.toml").exists()
            or (folder / ".git").exists()
            or (folder / "setup.py").exists()
        ):
            return folder
    return start


def open_paths(names: list[str]) -> tuple[Session, Path]:
    paths = [Path(n) for n in names or ["."]]
    for p in paths:
        if not p.exists():
            raise SystemExit(f"There is no file or folder called {p}.")
    root = root_of(paths)
    files = gather(root)
    focus = []
    for p in paths:
        full = p.resolve().relative_to(root).as_posix() if p.resolve() != root else ""
        focus += [
            f for f in files if (f == full or not full or f.startswith(full + "/")) and not is_test_file(f)
        ]
    if not focus:
        raise SystemExit("No Python files to check there.")
    sys.path.insert(0, str(root))
    return Session(files, focus=focus), root


def run(session: Session, strength: bool = True, quiet: bool = False) -> None:
    rows = session.outline()["functions"]
    for i, f in enumerate(rows, 1):
        if not quiet and sys.stderr.isatty():
            print(f"\r{i}/{len(rows)} {f['name'][:50]:50}", end="", file=sys.stderr)
        session.explore(f["id"])
        if strength and not session.explored[f["id"]].problem:
            session.strength(f["id"])
            session.adopt(f["id"])
    if not quiet and sys.stderr.isatty():
        print("\r" + " " * 70 + "\r", end="", file=sys.stderr)


def show(session: Session) -> None:
    data = session.overview()
    for f in data["functions"]:
        e = session.explored[f["id"]]
        if e.problem:
            print(f"{color('  skipped', '2')}  {f['path']}:{f['line']} {f['name']}  {e.problem}")
            continue
        s = session.strengths.get(f["id"])
        asks = [x for x in data["findings"] if x["function"] == f["id"] and x["asks"] and not x["answer"]]
        bugs = (
            f", catches {s.caught} of {s.caught + s.missed} planted bugs" if s and s.caught + s.missed else ""
        )
        print(
            f"{color('  explored', '32')} {f['path']}:{f['line']} {f['name']}  {len(e.trials)} calls, {e.coverage:.0%} of lines{bugs}"
        )
        for x in asks:
            print(
                f"     {color('?', '33;1')} {x['call']} {'raises' if x['outcome']['how'] == 'raised' else 'gives'} {x['outcome']['text']}"
            )
            print(color(f"       {x['doubts'][0]['why']}", "2"))
    waiting = data["summary"]["waiting"]
    print(
        f"\n{data['tried']:,} calls on {data['explored']} {'function' if data['explored'] == 1 else 'functions'}. {waiting} {'question' if waiting == 1 else 'questions'} for you, {data['summary']['tests']} examples ready to become tests."
    )


def save_tests(session: Session, root: Path) -> None:
    for name, text in session.tests().items():
        target = root / name
        if target.exists() and "written with TestPilot" not in target.read_text(encoding="utf-8")[:300]:
            print(f"{name} already exists and was not written by TestPilot, so it was left alone.")
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        print(f"Wrote {name}")


def ask(session: Session) -> None:
    waiting = sorted(
        (x for x in session.overview()["findings"] if x["asks"] and not x["answer"]),
        key=lambda x: -x["weight"],
    )
    if not waiting:
        print("Nothing to ask. Every result looked ordinary.")
    for i, x in enumerate(waiting, 1):
        o = x["outcome"]
        print(
            f"\n{i} of {len(waiting)}  {color(x['call'], '1')} {'raises' if o['how'] == 'raised' else 'gives'} {color(o['text'], '1')}"
        )
        for d in x["doubts"][:2]:
            print(f"  {d['why']}" + (f" (“{d['quote']}”)" if d["quote"] else ""))
        while True:
            said = input("  Is that right? [y]es, [n]o, [s]kip, [q]uit: ").strip().lower()[:1]
            if said == "q":
                return
            if said == "y":
                session.answer(x["id"], "yes")
            elif said == "s":
                session.answer(x["id"], "skip")
            elif said == "n":
                right = input("  What should it be? A value, or for example: raises ValueError: ")
                problem = session.answer(x["id"], "no", right).get("error")
                if problem:
                    print(f"  {problem}")
                    continue
            else:
                continue
            break


def changed_since(base: str, root: Path) -> tuple[dict[str, str], dict[str, str], list[str]]:
    """The files as they are now, as they were at the point where this branch left `base`, and the changed ones."""

    def git(*args: str) -> str:
        done = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)
        if done.returncode:
            raise SystemExit(f"git said: {done.stderr.strip()}")
        return done.stdout

    start = git("merge-base", base, "HEAD").strip()
    changed = [f for f in git("diff", "--name-only", "--relative", start, "--", "*.py").splitlines() if f]
    now = gather(root)
    old = dict(now)
    for f in changed:
        shown = subprocess.run(
            ["git", "show", f"{start}:./{f}"], cwd=root, capture_output=True, text=True, check=False
        )
        if shown.returncode == 0:
            old[f] = shown.stdout
        else:
            old.pop(f, None)
    return now, old, [f for f in changed if not is_test_file(f)]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="testpilot",
        description="Run Python code, find out what it does, and turn your answers into tests.",
    )
    parser.add_argument("--version", action="version", version=f"testpilot {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    one = sub.add_parser("check", help="explore code and list the results a person should look at")
    one.add_argument("paths", nargs="*")
    one.add_argument("--write", action="store_true", help="write the settled examples to tests/")
    one.add_argument(
        "--report", metavar="FILE", help="write a page in plain words, for people who do not read code"
    )
    one.add_argument("--json", action="store_true", help="print everything as JSON")
    two = sub.add_parser("ask", help="answer the questions here, then write the tests")
    two.add_argument("paths", nargs="*")
    three = sub.add_parser("pr", help="compare this branch with another one by running both")
    three.add_argument("--base", default="origin/main")
    three.add_argument("--comment", metavar="FILE", help="write a pull request comment to this file")
    three.add_argument("--fail-on-change", action="store_true", help="exit with 1 when behavior changed")
    four = sub.add_parser("sample", help="try a made-up project")
    four.add_argument("name", choices=sorted(SAMPLES))
    args = parser.parse_args(argv)

    if args.command == "sample":
        s: dict[str, Any] = sample(args.name)
        session = Session(s["files"], s.get("before"))
        run(session)
        show(session)
        if session.old_project:
            print("\n" + session.comment())
        return 0
    if args.command == "pr":
        root = Path.cwd()
        now, old, changed = changed_since(args.base, root)
        if not changed:
            text = "## TestPilot\n\nNo Python code changed.\n"
            print(text)
            if args.comment:
                Path(args.comment).write_text(text, encoding="utf-8")
            return 0
        sys.path.insert(0, str(root))
        session = Session(now, old)
        run(session)
        text = session.comment()
        print(text)
        if args.comment:
            Path(args.comment).write_text(text, encoding="utf-8")
        return int(args.fail_on_change and any(c["state"] == "different" for c in session.compare()))

    session, root = open_paths(args.paths)
    run(session, quiet=args.command == "check" and args.json)
    if args.command == "check" and args.json:
        print(json.dumps(session.overview(), indent=1))
    elif args.command == "check":
        show(session)
        if args.write:
            save_tests(session, root)
        if args.report:
            Path(args.report).write_text(session.report("What the code does"), encoding="utf-8")
            print(f"Wrote {args.report}")
    else:
        try:
            ask(session)
        except (EOFError, KeyboardInterrupt):
            print()
        save_tests(session, root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
