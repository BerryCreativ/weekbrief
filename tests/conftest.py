import datetime as dt
import os
import subprocess
from pathlib import Path

import pytest


def _git(repo: Path, *args: str, env: dict | None = None) -> None:
    full = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_SYSTEM="/dev/null")
    full.update(env or {})
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, env=full)


def commit(repo: Path, days_ago: int, subject: str, author: str = "Dana Reyes") -> None:
    (repo / "f.txt").write_text(f"{subject}\n{days_ago}\n{os.urandom(4).hex()}")
    _git(repo, "add", "f.txt")
    when = (dt.datetime.now() - dt.timedelta(days=days_ago)).strftime("%Y-%m-%dT12:00:00")
    _git(repo, "-c", "user.name=x", "-c", "user.email=x@example.com", "commit", "-q", "-m", subject,
         env={"GIT_AUTHOR_NAME": author, "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when,
              "GIT_COMMITTER_NAME": author, "GIT_COMMITTER_EMAIL": "x@example.com",
              "GIT_AUTHOR_EMAIL": "x@example.com"})


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    r = tmp_path / "shop"
    r.mkdir()
    _git(r, "init", "-q")
    commit(r, 30, "feat: old thing")
    commit(r, 5, "feat(search): match on product tags", "Priya Nair")
    commit(r, 4, "fix: wrong total when a coupon is removed", "Sam Ortiz")
    commit(r, 2, "docs: explain local setup")
    commit(r, 1, "Tidy the readme")
    return r
