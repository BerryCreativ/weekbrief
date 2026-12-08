"""Read recent commits from a local git repository (read-only)."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

_SEP = "\x1f"
_KINDS = ("feat", "fix", "docs", "test", "refactor", "perf", "build", "ci", "chore")
_PREFIX = re.compile(r"^(" + "|".join(_KINDS) + r")(\([^)]*\))?!?:\s*", re.IGNORECASE)


class GitError(RuntimeError):
    """The repository could not be read."""


@dataclass(frozen=True)
class Commit:
    sha: str  # 7 characters
    author: str
    date: str  # YYYY-MM-DD
    subject: str

    @property
    def kind(self) -> str:
        m = _PREFIX.match(self.subject)
        return m.group(1).lower() if m else "other"

    @property
    def title(self) -> str:
        return _PREFIX.sub("", self.subject, count=1).strip() or self.subject


def read_commits(repo: Path, days: int = 7, limit: int = 200) -> list[Commit]:
    """Return commits from the last `days` days, newest first, merges excluded."""
    repo = Path(repo)
    if days < 1 or days > 120:
        raise ValueError("days must be between 1 and 120")
    if not (repo / ".git").exists():
        raise GitError(f"{repo} is not a git repository")
    fmt = _SEP.join(["%h", "%an", "%ad", "%s"])
    cmd = [
        "git", "-C", str(repo), "log", "--no-merges",
        f"--since={days} days ago", f"--max-count={int(limit)}",
        "--date=short", f"--pretty=format:{fmt}",
    ]
    try:
        out = subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=30).stdout
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError) as exc:
        raise GitError(f"git log failed: {exc}") from exc
    commits = []
    for line in out.splitlines():
        parts = line.split(_SEP)
        if len(parts) == 4:
            sha, author, date, subject = parts
            commits.append(Commit(sha[:7], author, date, subject.strip()))
    return commits


def group_by_kind(commits: list[Commit]) -> dict[str, list[Commit]]:
    groups: dict[str, list[Commit]] = {}
    for c in commits:
        groups.setdefault(c.kind, []).append(c)
    return groups


def format_for_prompt(commits: list[Commit]) -> str:
    """One line per commit: `sha date kind: title (author)`."""
    if not commits:
        return "No commits in this period."
    return "\n".join(f"{c.sha} {c.date} {c.kind}: {c.title} ({c.author})" for c in commits)
