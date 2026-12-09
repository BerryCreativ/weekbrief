"""Deterministic draft built from git history.

The outline groups the week's commits by kind and writes the "since last week"
section from the saved history, so neither depends on the model getting it right.
The recent_commits tool returns it as a starting draft. After the model writes its
own draft, `finalize_draft` rebuilds the structure from git (grouping, every commit
cited once, the since-last-week line) and keeps any extra prose the model wrote.
The approval prompt shows the finished text, and that is the text that is saved.
"""

from __future__ import annotations

import re

from .gitlog import Commit
from .store import cited_ids, resolve_citation

HEADINGS = {
    "feat": "New",
    "fix": "Fixed",
    "perf": "Performance",
    "refactor": "Refactoring",
    "docs": "Docs",
    "test": "Tests",
    "build": "Build and CI",
    "ci": "Build and CI",
    "chore": "Maintenance",
    "other": "Other",
}
ORDER = ["New", "Fixed", "Performance", "Refactoring", "Docs", "Tests", "Build and CI",
         "Maintenance", "Other"]
SINCE_HEADING = "## Since last week"
_SINCE_WORDS = re.compile(r"since last|changed since|changes since|compared", re.IGNORECASE)

Previous = tuple[str, str] | None


def group_commits(commits: list[Commit]) -> dict[str, list[Commit]]:
    """Group commits under display headings, in a fixed heading order."""
    groups: dict[str, list[Commit]] = {}
    for c in commits:
        groups.setdefault(HEADINGS.get(c.kind, "Other"), []).append(c)
    return {h: groups[h] for h in ORDER if h in groups}


def since_last_week_line(commits: list[Commit], previous: Previous) -> str:
    if previous is None:
        return ("This is the first saved update, so there is no earlier update to compare "
                "with.")
    label, text = previous
    earlier = set()
    for t in cited_ids(text, commits):
        r = resolve_citation(t, commits)
        if r:
            earlier.add(r)
    if not commits:
        return f"No commits this week (compared with the update for {label})."
    fresh = [c for c in commits if c.sha.lower() not in earlier]
    if not fresh:
        return f"All {len(commits)} commits this week were already in the update for {label}."
    return f"{len(fresh)} of {len(commits)} commits this week are new since the update for {label}."


def _commit_sections(commits: list[Commit]) -> list[str]:
    if not commits:
        return ["No commits in this period.", ""]
    lines: list[str] = []
    for heading, items in group_commits(commits).items():
        lines.append(f"## {heading}")
        lines += [f"- {c.title} ({c.sha})" for c in items]
        lines.append("")
    return lines


def build_outline(commits: list[Commit], previous: Previous, label: str) -> str:
    lines = [f"# Weekly update {label}", ""]
    lines += _commit_sections(commits)
    lines += [SINCE_HEADING, since_last_week_line(commits, previous)]
    return "\n".join(lines).rstrip() + "\n"


def format_grouped_for_prompt(commits: list[Commit], previous: Previous, label: str) -> str:
    """recent_commits output: grouped commit list plus a draft to start from."""
    if not commits:
        listing = "No commits in this period."
    else:
        parts = []
        for heading, items in group_commits(commits).items():
            parts.append(f"{heading}:")
            parts += [f"  {c.sha} {c.date} {c.kind}: {c.title} ({c.author})" for c in items]
        listing = "\n".join(parts)
    return (listing + "\n\nDraft to start from (keep its headings, its commit ids in "
            "parentheses, and its \"Since last week\" line; you may reword the bullets):\n"
            + build_outline(commits, previous, label))


def _is_group_heading(text: str) -> bool:
    t = text.strip().lower()
    return t in {h.lower() for h in ORDER} or bool(_SINCE_WORDS.search(t))


# ---------------------------------------------------------------- finalizing

_HEADING = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
_BULLET = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
_FENCE = re.compile(r"^\s*(```|~~~)")


def _strip_fences(markdown: str) -> tuple[str, int]:
    """Unwrap a draft that is wrapped whole in a code fence; drop any other fenced block.

    Returns (text without fences, number of fenced blocks dropped).
    """
    lines = markdown.strip().splitlines()
    if len(lines) >= 2 and _FENCE.match(lines[0]) and _FENCE.match(lines[-1]) \
            and not any(_FENCE.match(x) for x in lines[1:-1]):
        lines = lines[1:-1]
    out: list[str] = []
    in_fence = False
    dropped = 0
    for line in lines:
        if _FENCE.match(line):
            if not in_fence:
                dropped += 1
            in_fence = not in_fence
            continue
        if not in_fence:
            out.append(line)
    return "\n".join(out), dropped


def _sections(markdown: str) -> tuple[str, list[tuple[str | None, list[str]]]]:
    """Split a draft into (title, sections).

    Any heading level can start a section. A heading that names a group ("New",
    "Since last week", at any level, including "# New") is always a section, never the
    title. The title is the first other heading, if it is a "#" heading or comes before
    any other text; lines the model wrote before it stay as prose.
    """
    title = ""
    sections: list[tuple[str | None, list[str]]] = []
    current: tuple[str | None, list[str]] = (None, [])
    for line in markdown.strip().splitlines():
        m = _HEADING.match(line.strip())
        if m:
            level, text = len(m.group(1)), m.group(2).strip()
            if not title and not sections and current[0] is None and not _is_group_heading(text) \
                    and (level == 1 or not any(x.strip() for x in current[1])):
                title = "# " + text
                continue
            sections.append(current)
            current = (text, [])
            continue
        current[1].append(line)
    sections.append(current)
    return title, [(h, b) for h, b in sections if h is not None or any(x.strip() for x in b)]


def _bullet_commit(line: str, commits: list[Commit]) -> str | None:
    ids = [r for r in (resolve_citation(t, commits) for t in cited_ids(line, commits)) if r]
    return ids[0] if len(set(ids)) == 1 else None


_LABEL_WORDS = sorted(
    {k.lower() for k in HEADINGS} | {v.lower() for v in HEADINGS.values()},
    key=len, reverse=True)
_LEADING_LABEL = re.compile(
    r"^(?:\*\*|__)?\s*(?:" + "|".join(re.escape(w) for w in _LABEL_WORDS) + r")"
    r"(?:\([^)]*\))?!?\s*:(?:\*\*|__)?\s*",
    re.IGNORECASE)


def strip_leading_kind_label(text: str) -> str:
    """Drop a kind label at the start of a bullet's text ("Docs: explain ...",
    "test(api): cover ..."), case-insensitive, including a repeated one
    ("Docs: Docs: ...").

    The bullet is placed under the matching "## Docs" style heading, so the label
    would read twice. Returns "" when nothing is left.
    """
    out = text.strip()
    for _ in range(3):
        new = _LEADING_LABEL.sub("", out, count=1).strip()
        if new == out:
            break
        out = new
    return out


def _kept_bullet(bullet: str | None, commit: Commit) -> str:
    """The model's bullet for this commit without a leading kind label; the git
    title when the model wrote none, or only the label (and the commit id)."""
    fallback = f"- {commit.title} ({commit.sha})"
    if bullet is None:
        return fallback
    text = strip_leading_kind_label(bullet[2:] if bullet.startswith("- ") else bullet)
    rest = re.sub(r"[\s()\[\]`*_]", "", text.replace(commit.sha, ""))
    if not rest:
        return fallback
    return "- " + text


def finalize_draft(
    markdown: str, commits: list[Commit], previous: Previous, label: str
) -> tuple[str, list[str]]:
    """Return (finished markdown, notes about what was changed or left out).

    - Title: the model's title line, or "# Weekly update <label>".
    - Commits: grouped by kind from git. A bullet the model wrote for exactly one
      commit is kept as its wording; commits the model left out are added.
    - Since last week: always the line computed from git and the saved history.
    - Other prose the model wrote is kept. Bullets that cite no commit, or a commit
      outside this week, are dropped and listed in the notes.
    """
    notes: list[str] = []
    markdown, fenced = _strip_fences(markdown)
    if fenced:
        notes.append(f"left out {fenced} code block(s) from the draft")
    title, sections = _sections(markdown)
    if not title:
        title = f"# Weekly update {label}"

    wording: dict[str, str] = {}
    extra: list[str] = []
    dropped: list[str] = []
    for heading, body in sections:
        is_since = heading is not None and bool(_SINCE_WORDS.search(heading))
        para: list[str] = []
        for line in body:
            if _BULLET.match(line):
                sha = _bullet_commit(line, commits)
                if sha and not is_since:
                    wording.setdefault(sha, "- " + _BULLET.sub("", line).strip())
                elif is_since:
                    pass  # replaced by the computed line
                else:
                    dropped.append(line.strip())
            elif line.strip():
                if not is_since:
                    para.append(line.rstrip())
        if para:
            extra += para + [""]

    missing = [c.sha for c in commits if c.sha.lower() not in wording]
    if missing:
        notes.append(f"added {len(missing)} commit(s) the draft did not cite: " + ", ".join(missing))
    if dropped:
        notes.append(f"removed {len(dropped)} bullet(s) that cite no commit from this week")

    out = [title, ""]
    out += extra
    if commits:
        for head, items in group_commits(commits).items():
            out.append(f"## {head}")
            for c in items:
                out.append(_kept_bullet(wording.get(c.sha.lower()), c))
            out.append("")
    else:
        out += ["No commits in this period.", ""]
    out += [SINCE_HEADING, since_last_week_line(commits, previous)]
    return "\n".join(out).rstrip() + "\n", notes
