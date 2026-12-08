import os
import stat

import pytest

from weekbrief import store
from weekbrief.gitlog import Commit

C = [Commit("7533395", "Dana", "2026-12-08", "chore: update dependencies"),
     Commit("abc1234", "Sam", "2026-12-07", "feat: a thing")]
PAD = " and some more words to make the draft long enough to pass"


@pytest.mark.parametrize("prose", [
    "Reached 1234567 users this week",
    "The old banner was effaced from the shop",
    "Build 2026121 shipped",
    "Deadbeef is a word here, and facade too",
])
def test_hex_looking_words_in_prose_are_not_commit_ids(prose):
    draft = f"# Week 50\n\n- {prose} (7533395){PAD}"
    store.check_draft(draft, C)  # must not raise


def test_seven_digit_number_alone_is_not_a_citation():
    with pytest.raises(store.UpdateRejected, match="cite the commit id"):
        store.check_draft(f"# Week 50\n\n- Reached 1234567 users this week{PAD}", C)


def test_unknown_id_in_parentheses_is_refused():
    with pytest.raises(store.UpdateRejected, match="ffff000"):
        store.check_draft(f"# T\n- thing (abc1234)\n- other (ffff000){PAD}", C)


def test_unknown_id_at_bullet_start_is_refused():
    with pytest.raises(store.UpdateRejected, match="ffff000"):
        store.check_draft(f"# T\n- ffff000 - other thing{PAD}", C)


def test_bullet_start_id_is_a_citation():
    store.check_draft(f"# Weekly Update\n\n## Commits\n- 7533395 - chore: update dependencies (Dana){PAD}", C)


def test_backticked_id_is_a_citation():
    store.check_draft(f"# T\n\nUpdated dependencies `7533395`.{PAD}", C)


def test_longer_citation_matches_its_seven_character_prefix():
    store.check_draft(f"# T\n\n- Dependencies updated (7533395ab){PAD}", C)


def test_longer_citation_that_matches_nothing_is_refused():
    with pytest.raises(store.UpdateRejected, match="1234abc"):
        store.check_draft(f"# T\n\n- Something (1234abc9){PAD}", C)


def test_uppercase_citation():
    store.check_draft(f"# T\n\n- Dependencies updated (ABC1234){PAD}", C)


def test_saved_file_is_readable_by_others(tmp_path):
    old = os.umask(0o077)
    try:
        p = store.write_update(tmp_path / "U", "2026-W50", "# T\n\n- x (7533395)" + PAD)
    finally:
        os.umask(old)
    assert stat.S_IMODE(p.stat().st_mode) == 0o644


@pytest.mark.parametrize("word", ["effaced", "deadbee", "facade", "decade"])
def test_marked_word_with_no_digit_is_not_a_citation(word):
    # in parentheses, in backticks, and at the start of a bullet
    for marked in (f"({word})", f"`{word}`", f"{word} - words"):
        store.check_draft(f"# T\n\n- Something was {marked} (7533395){PAD}" if not marked.endswith("words")
                          else f"# T\n\n- {marked} here (7533395){PAD}", C)


def test_all_digit_unknown_id_in_parentheses_is_still_refused():
    with pytest.raises(store.UpdateRejected, match="1234567"):
        store.check_draft(f"# T\n\n- Something (1234567) and (7533395){PAD}", C)


def test_unknown_id_with_a_digit_is_still_refused():
    with pytest.raises(store.UpdateRejected, match="effaced1"):
        store.check_draft(f"# T\n\n- Something (effaced1) and (7533395){PAD}", C)


def test_all_letter_real_commit_id_still_counts():
    commits = [Commit("abcdefa", "Sam", "2026-12-07", "feat: letters only")]
    assert store.cited_ids("- thing (abcdefa)", commits) == ["abcdefa"]
    store.check_draft(f"# T\n\n- thing (abcdefa){PAD}", commits)


def test_draft_that_only_cites_a_word_is_refused_as_citing_nothing():
    with pytest.raises(store.UpdateRejected, match="cite the commit id"):
        store.check_draft(f"# T\n\n- Something (effaced){PAD}", C)
