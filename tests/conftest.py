import textwrap

import pytest

from testpilot.samples import sample
from testpilot.session import Session


@pytest.fixture
def one():
    """Explore a single function from source and hand back the session and its id."""

    def make(source: str, name: str | None = None) -> tuple[Session, str]:
        s = Session({"m.py": textwrap.dedent(source)})
        fid = next(f.id for f in s.functions if name is None or f.name == name)
        s.explore(fid)
        return s, fid

    return make


@pytest.fixture
def opened():
    def make(name: str) -> Session:
        x = sample(name)
        s = Session(x["files"], x.get("before"))
        for f in s.outline()["functions"]:
            s.explore(f["id"])
        return s

    return make
