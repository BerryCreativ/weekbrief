from weekbrief import gitlog, store
from weekbrief.tools import make_tools


def tools_for(repo, tmp_path, label="2026-W50"):
    t = {fn.__name__: fn for fn in make_tools(repo, tmp_path / "UPDATES", days=7, label=label)}
    return t["recent_commits"], t["previous_update"], t["save_update"]


def test_recent_commits_lists_ids(repo, tmp_path):
    recent, _, _ = tools_for(repo, tmp_path)
    out = recent()
    listing = out.split("\n\nDraft to start from")[0]
    commit_lines = [l for l in listing.splitlines() if l.startswith("  ")]
    assert len(commit_lines) == 4
    assert {l.split()[0] for l in commit_lines} == {c.sha for c in gitlog.read_commits(repo, 7)}
    assert "match on product tags" in out
    assert "Draft to start from" in out


def test_previous_update(repo, tmp_path):
    _, prev, _ = tools_for(repo, tmp_path)
    assert prev().startswith("There is no earlier update.")
    assert "do not say \"no changes since last week\"" in prev()
    store.write_update(tmp_path / "UPDATES", "2026-W49", "# Week 49\nbody body body body body body body body")
    assert prev().startswith("Update for 2026-W49:")


def test_save_update_happy_path(repo, tmp_path):
    _, _, save = tools_for(repo, tmp_path)
    sha = gitlog.read_commits(repo, 7)[0].sha
    msg = save(f"# Week 50\n\n- Readme tidied ({sha}) and some more words to pass the length check")
    assert msg == "Saved 2026-W50.md"
    assert (tmp_path / "UPDATES" / "2026-W50.md").exists()


def test_save_update_refuses_made_up_ids_and_writes_nothing(repo, tmp_path):
    _, _, save = tools_for(repo, tmp_path)
    msg = save("# Week 50\n\n- Something happened (0000000) and enough words to pass the length check")
    assert msg.startswith("NOT SAVED:") and "0000000" in msg
    assert not (tmp_path / "UPDATES").exists()


def test_save_update_runs_against_the_live_history(repo, tmp_path):
    _, _, save = tools_for(repo, tmp_path)
    sha = gitlog.read_commits(repo, 7)[0].sha
    assert save(f"# W\n\n- ok ({sha}) plus enough words so that the length check is satisfied").startswith("Saved")
