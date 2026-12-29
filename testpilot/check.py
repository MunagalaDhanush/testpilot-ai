"""Run the finished test files with pytest itself, on real files in a temporary folder."""

from __future__ import annotations

import contextlib
import importlib
import io
import sys
import tempfile
import time
from pathlib import Path
from typing import Any


def run_pytest(files: dict[str, str], tests: dict[str, str]) -> dict[str, Any]:
    """The result of every test, by name. Says so when pytest is not installed."""
    try:
        import pytest
    except ImportError:
        return {"ran": False, "why": "pytest is not installed", "tests": []}

    results: dict[str, dict[str, Any]] = {}

    class Collect:
        def pytest_runtest_logreport(self, report: Any) -> None:
            if report.when == "call" or report.failed:
                results[report.nodeid] = {
                    "name": report.nodeid.split("::", 1)[-1],
                    "file": report.nodeid.split("::")[0],
                    "passed": report.passed,
                    "why": "" if report.passed else _last_line(str(report.longrepr)),
                }

        def pytest_collectreport(self, report: Any) -> None:
            if report.failed:
                results[report.nodeid or "file"] = {
                    "name": report.nodeid or "file",
                    "file": report.nodeid,
                    "passed": False,
                    "why": _last_line(str(report.longrepr)),
                }

    started = time.perf_counter()
    out = io.StringIO()
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        for path, text in {**files, **tests}.items():
            target = (root / path).resolve()
            if root.resolve() not in target.parents:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
        (root / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
        before, had_path = set(sys.modules), list(sys.path)
        sys.path[:0] = [str(root), *(str(root / d) for d in ("src", "lib", "python") if (root / d).is_dir())]
        importlib.invalidate_caches()
        dont_write, sys.dont_write_bytecode = sys.dont_write_bytecode, True
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                code = pytest.main(
                    [
                        "-q",
                        "-p",
                        "no:cacheprovider",
                        "--rootdir",
                        str(root),
                        "-c",
                        str(root / "pytest.ini"),
                        str(root / "tests"),
                    ],
                    plugins=[Collect()],
                )
        finally:
            sys.path[:] = had_path
            sys.dont_write_bytecode = dont_write
            for name in set(sys.modules) - before:
                origin = getattr(sys.modules[name], "__file__", None) or ""
                if origin.startswith((str(root), str(root.resolve()))) or not origin:
                    sys.modules.pop(name, None)
    rows = list(results.values())
    return {
        "ran": True,
        "tests": rows,
        "passed": sum(r["passed"] for r in rows),
        "failed": sum(not r["passed"] for r in rows),
        "seconds": round(time.perf_counter() - started, 2),
        "ok": int(code) == 0,
        "output": out.getvalue()[-6000:],
        "version": pytest.__version__,
    }


def _last_line(text: str) -> str:
    picked = [x[1:].strip() for x in text.splitlines() if x.startswith("E ")]
    return (picked[0] if picked else text.strip().splitlines()[-1] if text.strip() else "")[:300]
