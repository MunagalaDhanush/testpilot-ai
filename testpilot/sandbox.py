"""Load a project from memory and call its functions, with a limit on time and on what they may touch.

This keeps honest code from doing harm by accident, such as a function that deletes a file.
It is not a jail for hostile code. The website runs everything inside the browser, which is.
"""

from __future__ import annotations

import contextlib
import importlib.abc
import importlib.machinery
import inspect
import io
import itertools
import sys
import types
from collections.abc import Iterator
from typing import Any

from .model import Case, Function, Outcome
from .reader import module_name
from .values import TOOLS, Unwritable, describe, to_source

STEPS = 60_000  # lines of project code in one call
MOST = 50  # items taken from a generator


class Halt(BaseException):
    """Stops a call. It is not an Exception, so the code under test cannot catch it by accident."""


class TooLong(Halt):
    pass


class NotAllowed(Halt):
    pass


class OutsideCode(Halt):
    pass


BLOCKED = {
    "socket.connect",
    "socket.bind",
    "socket.getaddrinfo",
    "subprocess.Popen",
    "os.system",
    "os.exec",
    "os.posix_spawn",
    "os.fork",
    "os.remove",
    "os.rename",
    "os.rmdir",
    "os.mkdir",
    "os.chmod",
    "os.truncate",
    "shutil.rmtree",
    "shutil.copyfile",
    "shutil.move",
    "os.kill",
    "ctypes.dlopen",
    "webbrowser.open",
    "pty.spawn",
    "signal.pthread_kill",
    "os.putenv",
    "os.unsetenv",
}
_guard = {"on": False, "ready": False}


def _watch(event: str, args: tuple[Any, ...]) -> None:
    if not _guard["on"]:
        return
    if event in BLOCKED:
        raise NotAllowed(event)
    if event == "open" and len(args) > 1:
        mode, flags = args[1], args[2] if len(args) > 2 else 0
        writes = (isinstance(mode, str) and set(mode) & set("wax+")) or (
            mode is None and isinstance(flags, int) and flags & 3
        )
        if writes:
            raise NotAllowed("writing a file")


@contextlib.contextmanager
def guarded() -> Iterator[None]:
    if not _guard["ready"]:
        sys.addaudithook(_watch)
        _guard["ready"] = True
    _guard["on"] = True
    try:
        yield
    finally:
        _guard["on"] = False


class StandIn:
    """Takes the place of a package that is not installed, so the rest of the file can still load."""

    def __init__(self, name: str) -> None:
        self.__dict__["_name"] = name

    def _touch(self) -> None:
        if _guard["on"]:
            raise OutsideCode(self.__dict__["_name"])

    def __getattr__(self, name: str) -> StandIn:
        if name.startswith("__") and name.endswith("__"):
            raise AttributeError(name)
        self._touch()
        return StandIn(f"{self.__dict__['_name']}.{name}")

    def __setattr__(self, name: str, value: object) -> None:
        self._touch()

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        self._touch()
        if len(args) == 1 and not kwargs and isinstance(args[0], types.FunctionType | type):
            return args[0]  # Used as a decorator, so leave the function alone.
        return self

    def __mro_entries__(self, bases: tuple[Any, ...]) -> tuple[()]:
        return ()

    def __getitem__(self, key: object) -> StandIn:
        self._touch()
        return self

    def __iter__(self) -> Iterator[Any]:
        self._touch()
        return iter(())

    def __bool__(self) -> bool:
        self._touch()
        return False

    def __or__(self, other: object) -> StandIn:
        return self

    __ror__ = __or__

    def __enter__(self) -> StandIn:
        self._touch()
        return self

    def __exit__(self, *_: object) -> None: ...


class _Loader(importlib.abc.Loader):
    def __init__(self, project: Project, path: str | None) -> None:
        self.project, self.path = project, path

    def create_module(self, spec: importlib.machinery.ModuleSpec) -> types.ModuleType | None:
        return None

    def exec_module(self, module: types.ModuleType) -> None:
        if self.path is not None:
            exec(self.project.compiled(self.path), module.__dict__)


class _StandInLoader(importlib.abc.Loader):
    def create_module(self, spec: importlib.machinery.ModuleSpec) -> types.ModuleType:
        name = spec.name

        class Missing(types.ModuleType):
            def __getattr__(self, key: str) -> Any:
                if key.startswith("__") and key.endswith("__"):
                    raise AttributeError(key)
                return StandIn(f"{name}.{key}")

        return Missing(name)

    def exec_module(self, module: types.ModuleType) -> None:
        module.__dict__.setdefault("__path__", [])


class Project(importlib.abc.MetaPathFinder):
    """A set of files that import each other, held in memory."""

    def __init__(self, files: dict[str, str]) -> None:
        self.files = {p: s for p, s in files.items() if p.endswith(".py")}
        self.names = {module_name(p): p for p in self.files}
        self.folders = {n.rsplit(".", i)[0] for n in self.names for i in range(1, n.count(".") + 1)}
        self.missing: set[str] = set()
        self._code: dict[str, types.CodeType] = {}
        self._modules: dict[str, types.ModuleType] = {}
        self.errors: dict[str, str] = {}

    def compiled(self, path: str) -> types.CodeType:
        if path not in self._code:
            self._code[path] = compile(self.files[path], f"<{path}>", "exec", dont_inherit=True)
        return self._code[path]

    def replace(self, path: str, code: types.CodeType) -> None:
        """Swap in changed code. Used to plant a bug."""
        self._code[path] = code
        self._modules.clear()

    # Python asks this for every import that is not loaded yet.
    def find_spec(
        self, name: str, path: Any = None, target: Any = None
    ) -> importlib.machinery.ModuleSpec | None:
        found = self.names.get(name) or self._by_ending(name)
        if found:
            spec = importlib.machinery.ModuleSpec(name, _Loader(self, found), origin=f"<{found}>")
            spec.has_location = True
            if found.endswith("__init__.py") or name in self.folders:
                spec.submodule_search_locations = []
            return spec
        if name in self.folders:
            spec = importlib.machinery.ModuleSpec(
                name, _Loader(self, None), origin=f"<{name.replace('.', '/')}/__init__.py>"
            )
            spec.has_location = True
            spec.submodule_search_locations = []
            return spec
        return None

    def _by_ending(self, name: str) -> str | None:
        """`import pricing` finds `shop/pricing.py` when only one file fits."""
        if name.split(".")[0] in sys.stdlib_module_names:
            return None
        fits = [p for n, p in self.names.items() if n.endswith("." + name)]
        return fits[0] if len(fits) == 1 else None

    @contextlib.contextmanager
    def importing(self) -> Iterator[None]:
        """Make this project's modules importable, and leave no trace afterwards."""
        last = _Last(self)
        own = {n.split(".")[0] for n in self.names} | {n.split(".")[-1] for n in self.names}
        own -= set(sys.stdlib_module_names) | {"testpilot"}
        kept = {n: m for n, m in sys.modules.items() if n.split(".")[0] in own}
        for n in kept:
            del sys.modules[n]
        before = set(sys.modules)
        sys.meta_path.insert(0, self)
        sys.meta_path.append(last)
        try:
            sys.modules.update(self._modules)
            yield
            self._modules = {n: m for n, m in sys.modules.items() if _ours(m)}
        finally:
            sys.meta_path.remove(self)
            sys.meta_path.remove(last)
            for n in [n for n, m in sys.modules.items() if n not in before and _ours(m)]:
                del sys.modules[n]
            sys.modules.update(kept)

    def load(self, path: str) -> types.ModuleType:
        name = module_name(path)
        if name in self._modules:
            return self._modules[name]
        with (
            self.importing(),
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            try:
                with _limit(self.files, STEPS * 5):
                    return importlib.import_module(name)
            except Halt as e:
                raise LoadError(f"Loading {path} stopped: {_plain(e)}.") from None
            except BaseException as e:
                raise LoadError(f"Python could not load {path}. {type(e).__name__}: {e}") from None


def _ours(m: types.ModuleType | None) -> bool:
    spec = getattr(m, "__spec__", None)
    return isinstance(getattr(spec, "loader", None), _Loader | _StandInLoader)


class _Last(importlib.abc.MetaPathFinder):
    """Asked only after every other finder failed."""

    def __init__(self, project: Project) -> None:
        self.project = project

    def find_spec(
        self, name: str, path: Any = None, target: Any = None
    ) -> importlib.machinery.ModuleSpec | None:
        if name.split(".")[0] in sys.stdlib_module_names or not self._asked_by_project():
            return None
        self.project.missing.add(name.split(".")[0])
        spec = importlib.machinery.ModuleSpec(name, _StandInLoader())
        spec.submodule_search_locations = []
        return spec

    def _asked_by_project(self) -> bool:
        """An installed library may test for a package and cope without it, so leave that alone."""
        frame: types.FrameType | None = sys._getframe(2)
        while frame and ("importlib" in frame.f_code.co_filename or frame.f_code.co_filename == __file__):
            frame = frame.f_back
        return frame is not None and frame.f_code.co_filename.strip("<>") in self.project.files


class LoadError(Exception):
    pass


def _plain(e: Halt) -> str:
    if isinstance(e, TooLong):
        return "it ran for too long"
    if isinstance(e, OutsideCode):
        return f"it needs the package {str(e).split('.')[0]}, which is not here"
    return f"it tried to do something outside the program ({e})"


class _Trace:
    """Counts lines, and notes which ones ran and in what order."""

    def __init__(self, names: set[str], limit: int, main: str) -> None:
        self.names, self.left, self.main, self.keep = names, limit, main, bool(main)
        self.lines: set[int] = set()
        self.path: set[tuple[int, int]] = set()

    def start(self, frame: types.FrameType, event: str, arg: Any) -> Any:
        if frame.f_code.co_filename not in self.names:
            return None
        before = -frame.f_code.co_firstlineno

        def step(frame: types.FrameType, event: str, arg: Any) -> Any:
            nonlocal before
            if event == "line":
                self.left -= 1
                if self.left < 0:
                    raise TooLong
                if self.keep and frame.f_code.co_filename == self.main:
                    n = frame.f_lineno
                    self.lines.add(n)
                    self.path.add((before, n))
                    before = n
            return step

        return step


@contextlib.contextmanager
def _limit(files: Any, steps: int, main: str = "") -> Iterator[_Trace]:
    trace = _Trace({f"<{p}>" for p in files}, steps, f"<{main}>" if main else "")
    old = sys.gettrace()
    sys.settrace(trace.start)
    try:
        yield trace
    finally:
        sys.settrace(old)


class Caller:
    """Calls one function again and again, each time with fresh values."""

    def __init__(self, project: Project, fn: Function, steps: int = STEPS) -> None:
        self.project, self.fn, self.steps = project, fn, steps
        self.module = project.load(fn.path)
        self.names = {**TOOLS, **{k: v for k, v in vars(self.module).items() if not k.startswith("__")}}
        self._values: dict[str, types.CodeType] = {}
        self.first = [p.name for p in fn.params if p.position_only]
        if not fn.owner:
            found = inspect.unwrap(getattr(self.module, fn.short, None) or (lambda: None))
            code = getattr(found, "__code__", None)
            if code is None or code.co_filename != f"<{fn.path}>":
                raise LoadError("The file replaces this function with another version when it loads.")

    def value(self, text: str) -> Any:
        if text not in self._values:
            self._values[text] = compile(text, "<value>", "eval")
        return eval(self._values[text], dict(self.names))

    def __call__(self, case: Case, keep: bool = True) -> Outcome:
        fn = self.fn
        try:
            args = {n: self.value(v) for n, v in case.args}
            make = {n: self.value(v) for n, v in case.make}
        except Exception as e:
            return Outcome("stopped", message=f"The value could not be built: {e}")
        ahead = [args[n] for n in self.first if n in args]
        rest = {n: v for n, v in args.items() if n not in self.first}
        out, err = io.StringIO(), io.StringIO()
        before = {n: _snapshot(v, self.names) for n, v in args.items()}
        target: Any = None
        had: dict[str, str] = {}
        with (
            self.project.importing(),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
            _limit(self.project.files, self.steps, fn.path if keep else "") as trace,
            guarded(),
        ):
            try:
                if fn.owner:
                    owner = getattr(self.module, fn.owner)
                    if fn.make or not _is_static(owner, fn.short):
                        target = owner(**make)
                        had = _attributes(target, self.names)
                        trace.path.clear()
                        trace.lines.clear()
                    else:
                        target = owner
                    if fn.is_property:
                        result = getattr(target, fn.short)
                    else:
                        result = getattr(target, fn.short)(*ahead, **rest)
                else:
                    result = getattr(self.module, fn.short)(*ahead, **rest)
                result = _settle(result)
            except Halt as e:
                return Outcome(
                    "stopped",
                    message=_plain(e),
                    lines=frozenset(trace.lines),
                    path=frozenset(trace.path),
                    type=type(e).__name__,
                )
            except BaseException as e:
                if isinstance(e, KeyboardInterrupt | MemoryError):
                    raise
                sys.settrace(None)
                return self._error(e, trace, out.getvalue())
            sys.settrace(None)
            value, exact = describe(result, self.names)
        changed = {}
        for n, v in args.items():
            now = _snapshot(v, self.names)
            if now is not None and before[n] is not None and now != before[n]:
                changed[n] = now
        after = {}
        if fn.owner and target is not None and not isinstance(target, type):
            now_has = _attributes(target, self.names)
            after = {k: v for k, v in now_has.items() if had.get(k) != v}
        return Outcome(
            "returned",
            value=value,
            exact=exact,
            type=type(result).__name__,
            printed=out.getvalue()[:1000],
            changed=changed,
            after=after,
            lines=frozenset(trace.lines),
            path=frozenset(trace.path),
            steps=self.steps - trace.left,
        )

    def _error(self, e: BaseException, trace: _Trace, printed: str) -> Outcome:
        """Say where an error came from, and whether the code raised it on purpose."""
        line, on_purpose = 0, False
        tb = e.__traceback__
        while tb:
            path = tb.tb_frame.f_code.co_filename.strip("<>")
            if path in self.project.files:
                text = self.project.files[path].splitlines()
                here = text[tb.tb_lineno - 1].strip() if tb.tb_lineno <= len(text) else ""
                on_purpose = here.startswith(("raise", "assert")) or " raise " in here
                if path == self.fn.path:
                    line = tb.tb_lineno
            elif path != __file__:
                on_purpose = False
            tb = tb.tb_next
        message = str(e)
        if isinstance(e, KeyError) and e.args:
            message = repr(e.args[0])
        return Outcome(
            "raised",
            type=type(e).__name__,
            message=message[:300],
            on_purpose=on_purpose,
            line=line,
            printed=printed[:1000],
            lines=frozenset(trace.lines),
            path=frozenset(trace.path),
        )


def _is_static(owner: type, name: str) -> bool:
    return isinstance(inspect.getattr_static(owner, name, None), staticmethod | classmethod)


def _settle(result: Any) -> Any:
    """Take the items out of a generator, and finish a coroutine that never really waits."""
    if inspect.iscoroutine(result):
        try:
            result.send(None)
        except StopIteration as done:
            return done.value
        result.close()
        raise OutsideCode("asyncio")
    if inspect.isgenerator(result) or type(result).__name__ in (
        "map",
        "filter",
        "zip",
        "enumerate",
        "reversed",
        "list_iterator",
    ):
        return list(itertools.islice(result, MOST))
    return result


def _snapshot(value: Any, names: dict[str, Any]) -> str | None:
    if not isinstance(value, list | dict | set | types.SimpleNamespace) and not hasattr(value, "__dict__"):
        return None
    try:
        return to_source(value, names)
    except Unwritable:
        return None


def _attributes(target: Any, names: dict[str, Any]) -> dict[str, str]:
    out = {}
    for k, v in getattr(target, "__dict__", {}).items():
        try:
            out[k] = to_source(v, names)
        except Unwritable:
            continue
    return out
