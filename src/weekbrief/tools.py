"""The three tools the runtime can call.

Two are reads and run without a prompt. One writes a file, so it is declared
as a plain (write) tool and the runtime asks for approval before it runs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from openminion import tool

from . import gitlog, outline, store


@dataclass
class RunContext:
    """Shared between the tools and the approval prompt for one run."""

    repo: Path
    updates_dir: Path
    days: int = 7
    label: str = ""
    structure: str = "git"  # "git": finish the draft from git; "model": save the draft as written
    finished: dict[str, str] = field(default_factory=dict)  # model draft -> finished text

    def previous(self) -> outline.Previous:
        return store.latest_update(self.updates_dir, before=self.label)

    def commits(self) -> list[gitlog.Commit]:
        return gitlog.read_commits(self.repo, self.days)

    def finish(self, markdown: str) -> tuple[str, list[str]]:
        """The text that would be written for this model draft, plus notes."""
        store.check_draft(markdown, self.commits())
        if self.structure == "model":
            return markdown.strip() + "\n", []
        text, notes = outline.finalize_draft(markdown, self.commits(), self.previous(), self.label)
        store.check_draft(text, self.commits())
        return text, notes


def make_tools(
    repo: Path,
    updates_dir: Path,
    days: int = 7,
    label: str | None = None,
    structure: str = "git",
    context: RunContext | None = None,
):
    label = label or store.week_label()
    ctx = context or RunContext(Path(repo), Path(updates_dir), days, label, structure)

    @tool(min_scope="READ_ONLY", idempotent=True)
    def recent_commits() -> str:
        """List this week's commits, grouped by kind: id, date, kind, title, author.
        Then a draft to start from. Use these ids when you cite a change."""
        return outline.format_grouped_for_prompt(ctx.commits(), ctx.previous(), ctx.label)

    @tool(min_scope="READ_ONLY", idempotent=True)
    def previous_update() -> str:
        """Return the earlier saved update so you can say what changed since,
        or a note that there is none."""
        found = ctx.previous()
        if not found:
            return ("There is no earlier update. This is the first saved update, so do not "
                    "say \"no changes since last week\".")
        old_label, text = found
        return f"Update for {old_label}:\n{text}"

    @tool
    def save_update(markdown: str) -> str:
        """Save the finished weekly update as markdown. It must start with a
        title line and cite commit ids from recent_commits. The person running
        this tool is asked to approve before anything is written."""
        try:
            text, _ = ctx.finish(markdown)
            ctx.finished[markdown] = text
            path = store.write_update(ctx.updates_dir, ctx.label, text)
        except store.UpdateRejected as exc:
            return f"NOT SAVED: {exc}"
        return f"Saved {path.name}"

    return recent_commits, previous_update, save_update
