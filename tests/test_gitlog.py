import pytest

from weekbrief import gitlog


def test_reads_only_recent_commits_newest_first(repo):
    commits = gitlog.read_commits(repo, days=7)
    assert [c.subject for c in commits] == [
        "Tidy the readme",
        "docs: explain local setup",
        "fix: wrong total when a coupon is removed",
        "feat(search): match on product tags",
    ]
    assert all(len(c.sha) == 7 for c in commits)
    assert commits[0].author == "Dana Reyes"


def test_longer_window_includes_older_commits(repo):
    assert len(gitlog.read_commits(repo, days=60)) == 5


def test_kind_and_title(repo):
    by = {c.subject: c for c in gitlog.read_commits(repo, days=7)}
    c = by["feat(search): match on product tags"]
    assert (c.kind, c.title) == ("feat", "match on product tags")
    assert by["Tidy the readme"].kind == "other"
    assert by["Tidy the readme"].title == "Tidy the readme"


def test_group_by_kind(repo):
    groups = gitlog.group_by_kind(gitlog.read_commits(repo, days=7))
    assert sorted(groups) == ["docs", "feat", "fix", "other"]
    assert len(groups["fix"]) == 1


def test_format_for_prompt(repo):
    text = gitlog.format_for_prompt(gitlog.read_commits(repo, days=7))
    lines = text.splitlines()
    assert len(lines) == 4
    assert lines[1].split(" ")[0] in {c.sha for c in gitlog.read_commits(repo, 7)}
    assert lines[2].endswith("fix: wrong total when a coupon is removed (Sam Ortiz)")
    assert gitlog.format_for_prompt([]) == "No commits in this period."


def test_short_window(repo):
    # commits are made at noon, so 1-2 day old ones are inside 3 days and the 4 day old one is not
    assert [c.subject for c in gitlog.read_commits(repo, days=3)] == ["Tidy the readme", "docs: explain local setup"]


def test_not_a_repo(tmp_path):
    with pytest.raises(gitlog.GitError):
        gitlog.read_commits(tmp_path)


@pytest.mark.parametrize("days", [0, -1, 121])
def test_bad_days(repo, days):
    with pytest.raises(ValueError):
        gitlog.read_commits(repo, days=days)


def test_merges_are_excluded(repo):
    import subprocess
    env = ["git", "-C", str(repo), "-c", "user.name=x", "-c", "user.email=x@e.com"]
    subprocess.run(env + ["checkout", "-q", "-b", "side"], check=True)
    (repo / "g.txt").write_text("g")
    subprocess.run(env + ["add", "g.txt"], check=True)
    subprocess.run(env + ["commit", "-q", "-m", "fix: side work"], check=True)
    subprocess.run(env + ["checkout", "-q", "-"], check=True)
    (repo / "h.txt").write_text("h")
    subprocess.run(env + ["add", "h.txt"], check=True)
    subprocess.run(env + ["commit", "-q", "-m", "docs: main work"], check=True)
    subprocess.run(env + ["merge", "-q", "--no-ff", "-m", "Merge side", "side"], check=True)
    subjects = [c.subject for c in gitlog.read_commits(repo, 7)]
    assert "Merge side" not in subjects
    assert "fix: side work" in subjects
