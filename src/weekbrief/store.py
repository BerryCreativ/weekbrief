"""Where finished updates live, and the rules for writing them."""

from __future__ import annotations

import datetime as dt
import os
import re
import tempfile
from pathlib import Path

from .gitlog import Commit

_LABEL = re.compile(r"^\d{4}-W\d{2}$")
# A cited commit id is one the writer marked as an id, in one of three ways:
#   in parentheses or backticks:  (abc1234)  (`abc1234`)  `abc1234`
#   at the start of a bullet:     - abc1234 - title
# A bare 7-character hex-looking word in prose ("1234567 users", "effaced", "2026121")
# is not a citation, so it is not checked against the week's history. A marked token with
# no digit at all ("(effaced)") is a word unless it matches a known commit (see cited_ids).
_HEX = r"[0-9a-fA-F]{7,40}"
_CITED = re.compile(
    r"\(`?(" + _HEX + r")`?\)"                                  # (abc1234)
    r"|(?<![0-9A-Za-z])`(" + _HEX + r")`(?![0-9A-Za-z])"          # `abc1234`
    r"|^[ \t]*(?:[-*+]|\d+[.)])[ \t]+`?(" + _HEX + r")`?(?=[ \t]*[-:\u2013\u2014(]|[ \t]*$)",  # - abc1234 - ...
    re.MULTILINE,
)


class UpdateRejected(ValueError):
    """The draft failed a check; the message says how to fix it."""


def week_label(day: dt.date | None = None) -> str:
    day = day or dt.date.today()
    iso = day.isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def update_path(updates_dir: Path, label: str) -> Path:
    if not _LABEL.match(label):
        raise UpdateRejected(f"week label must look like 2026-W50, got {label!r}")
    root = Path(updates_dir).resolve()
    path = (root / f"{label}.md").resolve()
    if path.parent != root:
        raise UpdateRejected("update path escapes the updates folder")
    return path


def latest_update(updates_dir: Path, before: str | None = None) -> tuple[str, str] | None:
    """Return (label, text) of the newest saved update, optionally older than `before`."""
    root = Path(updates_dir)
    if not root.is_dir():
        return None
    labels = sorted(p.stem for p in root.glob("*.md") if _LABEL.match(p.stem))
    if before:
        labels = [l for l in labels if l < before]
    if not labels:
        return None
    label = labels[-1]
    return label, (root / f"{label}.md").read_text(encoding="utf-8")


def cited_ids(text: str, commits: list[Commit] | None = None) -> list[str]:
    """Commit ids the draft cites, in order of first appearance, lower-cased.

    A marked token (in parentheses, backticks or at the start of a bullet) counts as a
    citation only if it could be a commit id: it has at least one digit, or it matches
    a known commit. So "(effaced)" and "(deadbee)" are words, while "(7533395)" (all
    digits) and any real commit id still count. A made-up id that is all letters is
    therefore not noticed; the "cite the commit id" check still catches a draft with no
    real citation, and the finishing step drops a bullet that cites no real commit.
    """
    known = {c.sha.lower() for c in commits or []}
    found: list[str] = []
    for m in _CITED.finditer(text):
        token = next(g for g in m.groups() if g).lower()
        if token in found:
            continue
        if not any(ch.isdigit() for ch in token) and not any(token.startswith(k) for k in known):
            continue
        found.append(token)
    return found


def resolve_citation(token: str, commits: list[Commit]) -> str | None:
    """Return the 7-character id of the one commit this citation names, else None.

    A longer citation (8 or more characters) matches a commit whose 7-character id is
    its prefix. A citation that matches two commits is ambiguous and returns None.
    """
    known = {c.sha.lower() for c in commits}
    if token in known:
        return token
    matches = {k for k in known if token.startswith(k)}
    return matches.pop() if len(matches) == 1 else None


def check_draft(markdown: str, commits: list[Commit]) -> None:
    """Raise UpdateRejected unless the draft is grounded in the real commit list."""
    text = markdown.strip()
    if len(text) < 40:
        raise UpdateRejected("draft is too short; write a title and at least one bullet")
    if len(text) > 6000:
        raise UpdateRejected("draft is longer than 6000 characters; shorten it")
    if not text.startswith("#"):
        raise UpdateRejected("draft must start with a markdown title line")
    cited = cited_ids(text, commits)
    unknown = [t for t in cited if resolve_citation(t, commits) is None]
    if unknown:
        raise UpdateRejected(
            "these commit ids are not in this week's history: " + ", ".join(unknown)
            + ". Cite only ids from the recent_commits list, each in parentheses."
        )
    if commits and not cited:
        raise UpdateRejected(
            "cite the commit id for each change you mention; put the 7-character id in "
            "parentheses at the end of the bullet, for example (abc1234)"
        )


def write_update(updates_dir: Path, label: str, markdown: str) -> Path:
    """Write atomically. Overwrites that week's file if it exists."""
    path = update_path(updates_dir, label)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-", suffix=".md")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(markdown.strip() + "\n")
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return path
