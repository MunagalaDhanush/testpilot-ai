import json
import subprocess

import pytest

from testpilot.cli import main


@pytest.fixture
def repo(tmp_path, monkeypatch):
    def git(*args):
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
            cwd=tmp_path,
            check=True,
            capture_output=True,
        )

    (tmp_path / "pyproject.toml").write_text("")
    (tmp_path / "price.py").write_text("def fee(days: int) -> int:\n    return 0 if days >= 7 else 5\n")
    git("init", "-b", "main")
    git("add", ".")
    git("commit", "-m", "one")
    git("checkout", "-b", "work")
    monkeypatch.chdir(tmp_path)
    return tmp_path, git


def test_check_writes_tests_that_pass(repo, capsys):
    folder, _ = repo
    assert main(["check", "price.py", "--write"]) == 0
    assert "explored" in capsys.readouterr().out
    assert "test_fee" in (folder / "tests/test_price.py").read_text()


def test_someone_elses_test_file_is_never_overwritten(repo, capsys):
    folder, _ = repo
    (folder / "tests").mkdir()
    (folder / "tests/test_price.py").write_text("# mine\n")
    main(["check", "price.py", "--write"])
    assert (folder / "tests/test_price.py").read_text() == "# mine\n"
    assert "left alone" in capsys.readouterr().out


def test_json_output_is_json(repo, capsys):
    main(["check", "price.py", "--json"])
    assert json.loads(capsys.readouterr().out)["explored"] == 1


def test_pr_compares_with_the_base_branch(repo, capsys):
    folder, git = repo
    (folder / "price.py").write_text("def fee(days: int) -> int:\n    return 0 if days > 7 else 5\n")
    git("commit", "-am", "two")
    assert main(["pr", "--base", "main", "--comment", "out.md", "--fail-on-change"]) == 1
    text = (folder / "out.md").read_text()
    assert "`fee(7)`" in text
    assert "1 function behaves differently" in text


def test_pr_without_python_changes_is_quiet(repo, capsys):
    assert main(["pr", "--base", "main"]) == 0
    assert "No Python code changed" in capsys.readouterr().out


def test_ask_turns_answers_into_tests(repo, monkeypatch, capsys):
    folder, _ = repo
    (folder / "price.py").write_text(
        "def mean(values: list[int]) -> float:\n    return sum(values) / len(values)\n"
    )
    replies = iter(["n", "nonsense", "n", "raises ValueError"])
    monkeypatch.setattr("builtins.input", lambda _="": next(replies))
    main(["ask", "price.py"])
    text = (folder / "tests/test_price.py").read_text()
    assert "pytest.raises(ValueError)" in text
    assert "needs quotes" in capsys.readouterr().out


def test_a_wrong_path_gets_a_clear_message():
    with pytest.raises(SystemExit, match="no file or folder"):
        main(["check", "nowhere.py"])
