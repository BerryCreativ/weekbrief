"""Agent wiring."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from openminion import Agent

from .tools import make_tools

INSTRUCTIONS = """You write a short weekly update for a software project from its git history.
Steps: call recent_commits; call previous_update; write the update in markdown;
call save_update with it.
Rules for the update:
- Start from the "Draft to start from" in the recent_commits result.
- First line is a title that starts with '# '.
- Keep the draft's headings, which group the changes (New, Fixed, Docs, ...).
- Every bullet ends with the 7-character commit id in parentheses, taken from recent_commits.
- Keep the draft's "Since last week" line as it is.
- Plain, specific wording. No commit ids you were not given.
If save_update says NOT SAVED, fix the problem it names and call save_update again."""


def build_agent(
    repo: Path,
    updates_dir: Path,
    config_path: str | None = None,
    session_id: str | None = None,
    days: int = 7,
    label: str | None = None,
    structure: str = "git",
    context=None,
) -> Agent:
    return Agent(
        instructions=INSTRUCTIONS,
        tools=list(make_tools(repo, updates_dir, days, label, structure, context)),
        config_path=config_path,
        session_id=session_id or f"weekbrief-{Path(repo).resolve().name}",
        name="weekbrief",
    )


ApproveFn = Callable[[str, dict, str], bool]


def run_once(agent: Agent, approve: ApproveFn, timeout_seconds: float = 900.0):
    return agent.run(
        "Use the recent_commits tool to get the commit list, then the previous_update tool, "
        "then write a status note that summarises those commits, then call the save_update tool "
        "with the markdown.",
        approval_callback=approve,
        timeout_seconds=timeout_seconds,
    )
