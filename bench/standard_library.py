"""Measure TestPilot on code its author did not write: pure functions from Python's standard library.

    python bench/standard_library.py

For every public function it can call, TestPilot explores the code with no help. Then small bugs are
planted one at a time, and the examples it picked are run against each of them.
"""

from __future__ import annotations

import importlib.util
import json
import platform
import time
from pathlib import Path

from testpilot.explore import explore
from testpilot.reader import read_module, share_hints
from testpilot.sandbox import Project
from testpilot.strength import measure

MODULES = [
    "bisect",
    "calendar",
    "colorsys",
    "difflib",
    "fnmatch",
    "heapq",
    "html",
    "keyword",
    "posixpath",
    "quopri",
    "shlex",
    "statistics",
    "string",
    "stringprep",
    "textwrap",
]


def main() -> dict[str, object]:
    rows = []
    started = time.perf_counter()
    for name in MODULES:
        spec = importlib.util.find_spec(name)
        if not spec or not spec.origin or not spec.origin.endswith(".py"):
            continue
        path = f"copy_of_{name}.py"  # another name, so the real module stays untouched
        source = Path(spec.origin).read_text(encoding="utf-8")
        module = read_module(path, source)
        share_hints(module.functions)
        project = Project({path: source})
        for fn in module.functions:
            if fn.private or fn.owner:
                continue
            e = explore(project, fn, module.functions)
            s = measure(project, e, module.functions)
            rows.append(
                {
                    "function": f"{name}.{fn.name}",
                    "ran": e.problem is None,
                    "why": e.problem or "",
                    "coverage": round(e.coverage, 3),
                    "caught": s.caught,
                    "missed": s.missed,
                    "harmless": s.harmless,
                    "examples": len(e.findings),
                }
            )
    ran = [r for r in rows if r["ran"]]
    caught, missed, harmless = (sum(r[k] for r in ran) for k in ("caught", "missed", "harmless"))
    total = {
        "python": platform.python_version(),
        "functions": len(rows),
        "ran": len(ran),
        "line_coverage": round(sum(r["coverage"] for r in ran) / len(ran), 3),
        "planted": caught + missed + harmless,
        "caught": caught,
        "missed": missed,
        "no_difference_found": harmless,
        "caught_of_all": round(caught / (caught + missed + harmless), 3),
        "caught_after_adding_examples": round((caught + missed) / (caught + missed + harmless), 3),
        "seconds": round(time.perf_counter() - started, 1),
    }
    return {"total": total, "rows": rows}


if __name__ == "__main__":
    result = main()
    for r in result["rows"]:  # type: ignore[attr-defined]
        print(
            f"{r['function']:36} cov={r['coverage']:<6} caught={r['caught']:<3} missed={r['missed']:<3} none={r['harmless']:<3} {r['why']}"
        )
    print(json.dumps(result["total"], indent=2))
    Path(__file__).with_name("standard_library.json").write_text(
        json.dumps(result, indent=1) + "\n", encoding="utf-8"
    )
