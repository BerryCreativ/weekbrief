import datetime as dt

import pytest

from weekbrief import store
from weekbrief.gitlog import Commit

C = [Commit("abc1234", "Dana", "2026-12-07", "feat: a thing"),
     Commit("def5678", "Sam", "2026-12-06", "fix: another")]
GOOD = "# Week 50\n\n## New\n- A thing shipped (abc1234)\n\n## Fixed\n- Another (def5678)\n"


def test_week_label():
    assert store.week_label(dt.date(2026, 12, 8)) == "2026-W50"
    assert store.week_label(dt.date(2026, 1, 1)) == "2026-W01"
    assert store.week_label(dt.date(2027, 1, 1)) == "2026-W53"


def test_good_draft_passes():
    store.check_draft(GOOD, C)


@pytest.mark.parametrize("draft,needle", [
    ("# t", "too short"),
    ("x" * 7000, "longer than"),
    ("No title here, only a very long sentence about nothing in particular at all.", "title line"),
    ("# T\n- thing (abc1234)\n- other (ffff000)\n- more words here to pad the draft", "ffff000"),
    ("# T\n- thing shipped without citing anything at all in this bullet list", "cite the commit id"),
])
def test_bad_drafts_are_rejected_with_a_fix_hint(draft, needle):
    with pytest.raises(store.UpdateRejected, match=needle):
        store.check_draft(draft, C)


def test_no_commits_needs_no_citation():
    store.check_draft("# Quiet week\n\nNothing was merged this week, so there is nothing to report.", [])


def test_write_and_read_back(tmp_path):
    p = store.write_update(tmp_path / "UPDATES", "2026-W50", GOOD)
    assert p.read_text() == GOOD.strip() + "\n"
    store.write_update(tmp_path / "UPDATES", "2026-W50", GOOD + "more\n")  # overwrite is allowed
    assert p.read_text().endswith("more\n")
    assert not [f for f in p.parent.iterdir() if f.name.startswith(".tmp-")]


@pytest.mark.parametrize("label", ["../x", "2026-W5", "2026-W50/../../x", "", "week50", "2026-W50.md"])
def test_label_must_be_a_week(tmp_path, label):
    with pytest.raises(store.UpdateRejected):
        store.update_path(tmp_path, label)


def test_latest_update_and_before(tmp_path):
    d = tmp_path / "UPDATES"
    assert store.latest_update(d) is None
    store.write_update(d, "2026-W48", "# one\nbody body body body body body body body body body")
    store.write_update(d, "2026-W49", "# two\nbody body body body body body body body body body")
    assert store.latest_update(d)[0] == "2026-W49"
    assert store.latest_update(d, before="2026-W49")[0] == "2026-W48"
    assert store.latest_update(d, before="2026-W48") is None
    (d / "notes.md").write_text("ignored")
    assert store.latest_update(d)[0] == "2026-W49"
