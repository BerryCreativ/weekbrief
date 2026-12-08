from pathlib import Path

from weekbrief import gitlog, outline, store
from weekbrief.gitlog import Commit
from weekbrief.tools import RunContext, make_tools

RUN4 = """# Weekly Update

## Commits
- 7533395 - chore: update dependencies (Dana Reyes)
- 43ba0e2 - test: cover empty-cart checkout (Priya Nair)
- 851f8b2 - fix: order emails showed the wrong shipping date (Sam Ortiz)
- df27319 - feat: match on product tags (Priya Nair)
- 3f172d4 - docs: explain how to run the store locally (Dana Reyes)
- 27f24ed - fix: checkout button stuck after a card error (Sam Ortiz)
- f0ae139 - feat: save cart between visits (Dana Reyes)

## What changed since last week
- No changes
"""
C = [Commit("7533395", "Dana", "2026-12-08", "chore: update dependencies"),
     Commit("43ba0e2", "Priya", "2026-12-07", "test: cover empty-cart checkout"),
     Commit("851f8b2", "Sam", "2026-12-06", "fix: order emails showed the wrong shipping date"),
     Commit("df27319", "Priya", "2026-12-05", "feat(search): match on product tags"),
     Commit("3f172d4", "Dana", "2026-12-04", "docs: explain how to run the store locally"),
     Commit("27f24ed", "Sam", "2026-12-03", "fix: checkout button stuck after a card error"),
     Commit("f0ae139", "Dana", "2026-12-02", "feat: save cart between visits")]


def test_outline_is_grouped_and_says_first_update():
    text = outline.build_outline(C, None, "2026-W50")
    assert text.startswith("# Weekly update 2026-W50\n")
    assert text.index("## New") < text.index("## Fixed") < text.index("## Docs") < text.index("## Tests") < text.index("## Maintenance")
    assert "- match on product tags (df27319)" in text
    assert "This is the first saved update" in text
    assert "No changes" not in text


def test_finalize_fixes_recorded_run4_output():
    text, notes = outline.finalize_draft(RUN4, C, None, "2026-W50")
    assert "## Commits" not in text
    assert "## New\n- df27319 - feat: match on product tags (Priya Nair)" in text
    assert "No changes" not in text
    assert text.rstrip().endswith("This is the first saved update, so there is no earlier update to compare with.")
    for c in C:
        assert text.count(c.sha) == 1
    store.check_draft(text, C)


def test_since_last_week_counts_new_commits():
    prev = ("2026-W49", "# W49\n- save cart between visits (f0ae139)\n- tags (df27319)\n")
    line = outline.since_last_week_line(C, prev)
    assert line == "5 of 7 commits this week are new since the update for 2026-W49."
    all_prev = ("2026-W49", "\n".join(f"- x ({c.sha})" for c in C))
    assert outline.since_last_week_line(C, all_prev) == "All 7 commits this week were already in the update for 2026-W49."


def test_finalize_adds_commits_the_model_left_out_and_drops_uncited_bullets():
    draft = "# Week\n\n## Fixed\n- Checkout fixed (27f24ed)\n- Something vague with no id at all\n"
    text, notes = outline.finalize_draft(draft, C, None, "2026-W50")
    assert "- Checkout fixed (27f24ed)" in text
    assert "Something vague" not in text
    for c in C:
        assert c.sha in text
    assert any(n.startswith("added 6 commit(s)") for n in notes)
    assert any("removed 1 bullet" in n for n in notes)


def test_finalize_keeps_other_prose():
    draft = "# Week\n\nA short summary sentence from the model.\n\n- x (7533395)\n"
    text, _ = outline.finalize_draft(draft, C, None, "2026-W50")
    assert "A short summary sentence from the model." in text


def test_save_update_writes_finished_text_and_model_mode_keeps_draft(repo, tmp_path):
    commits = gitlog.read_commits(repo, 7)
    sha = commits[0].sha
    draft = f"# Week 50\n\n## Commits\n- Tidied ({sha})\n\n## What changed since last week\n- No changes\n"
    t = {f.__name__: f for f in make_tools(repo, tmp_path / "A", 7, "2026-W50")}
    assert t["save_update"](draft) == "Saved 2026-W50.md"
    saved = (tmp_path / "A" / "2026-W50.md").read_text()
    assert "No changes" not in saved and "## Since last week" in saved
    assert all(c.sha in saved for c in commits)
    t2 = {f.__name__: f for f in make_tools(repo, tmp_path / "B", 7, "2026-W50", structure="model")}
    assert t2["save_update"](draft) == "Saved 2026-W50.md"
    assert (tmp_path / "B" / "2026-W50.md").read_text() == draft


def test_approval_prompt_shows_what_will_be_written(repo, tmp_path, capsys):
    from weekbrief.cli import make_approver
    ctx = RunContext(repo, tmp_path / "U", 7, "2026-W50", "git")
    approve = make_approver(True, None, ctx)
    sha = gitlog.read_commits(repo, 7)[0].sha
    draft = f"# Week 50\n\n## Commits\n- Tidied ({sha})\n\n## What changed since last week\n- No changes\n"
    assert approve("save_update", {"markdown": draft}, "call_x_1") is True
    err = capsys.readouterr().err
    assert "draft as written by the model" in err and "will be written" in err
    assert err.index("will be written") < err.rindex("## Since last week")


def test_outline_only_cli(repo, tmp_path, capsys):
    from weekbrief.cli import main
    rc = main(["--repo", str(repo), "--updates", str(tmp_path / "U"), "--label", "2026-W50",
               "--outline-only", "--yes"])
    assert rc == 0
    text = (tmp_path / "U" / "2026-W50.md").read_text()
    assert "## Since last week" in text and "first saved update" in text
