import json
from pathlib import Path

from weekbrief import outline
from weekbrief.gitlog import Commit

C = [Commit("ab67a0c", "Dana", "2026-12-08", "chore: update dependencies"),
     Commit("5bd4e7e", "Priya", "2026-12-07", "test: cover empty-cart checkout"),
     Commit("03c3263", "Sam", "2026-12-06", "fix: order emails showed the wrong shipping date"),
     Commit("17f0b79", "Priya", "2026-12-05", "feat(search): match on product tags"),
     Commit("7990b99", "Dana", "2026-12-04", "docs: explain how to run the store locally"),
     Commit("a5c5043", "Sam", "2026-12-03", "fix: checkout button stuck after a card error"),
     Commit("d8e50a8", "Dana", "2026-12-02", "feat: save cart between visits")]

RUN5 = """## Weekly update 2026-W50

### New
- match on product tags (17f0b79)
- save cart between visits (d8e50a8)

### Fixed
- order emails showed the wrong shipping date (03c3263)
- checkout button stuck after a card error (a5c5043)

### Docs
- explain how to run the store locally (7990b99)

### Tests
- cover empty-cart checkout (5bd4e7e)

### Maintenance
- update dependencies (ab67a0c)

### Since last week
This is the first saved update, so there is no earlier update to compare with.
"""


def test_level_two_title_and_level_three_headings_are_not_kept_as_prose():
    text, notes = outline.finalize_draft(RUN5, C, None, "2026-W50")
    assert text.startswith("# Weekly update 2026-W50\n")
    assert "###" not in text
    assert text.count("## New") == 1 and text.count("## Since last week") == 1
    for c in C:
        assert text.count(c.sha) == 1


def test_run5_recorded_draft_if_present():
    p = Path(__file__).resolve().parents[1] / "docs" / "runs" / "run5_approval_request.jsonl"
    if not p.exists():
        return
    draft = json.loads(p.read_text().splitlines()[0])["details"]["markdown"]
    text, _ = outline.finalize_draft(draft, C, None, "2026-W50")
    assert "###" not in text


def test_draft_that_starts_with_a_group_heading_gets_the_default_title():
    text, _ = outline.finalize_draft("## New\n- match on product tags (17f0b79)\n", C, None, "2026-W50")
    assert text.startswith("# Weekly update 2026-W50\n")
    assert "###" not in text


def _fin(draft):
    return outline.finalize_draft(draft, C, None, "2026-W50")


def test_level_one_group_heading_is_not_duplicated():
    text, _ = _fin("# New\n- match on product tags (17f0b79)\n")
    assert text.startswith("# Weekly update 2026-W50\n")
    assert text.count("New\n") == 1 and "# New" in text
    assert text.count("\n# ") == 0  # only the title is level 1


def test_level_one_groups_after_a_title():
    text, _ = _fin("# Weekly update 2026-W50\n\n# New\n- match on product tags (17f0b79)\n\n# Fixed\n- checkout button stuck after a card error (a5c5043)\n")
    assert text.startswith("# Weekly update 2026-W50\n")
    assert text.count("## New") == 1 and text.count("## Fixed") == 1
    assert "\n# New" not in text and "\n# Fixed" not in text


def test_whole_draft_wrapped_in_a_code_fence_is_unwrapped():
    text, notes = _fin("```markdown\n# Weekly update 2026-W50\n\n## New\n- match on product tags (17f0b79)\n```\n")
    assert "```" not in text
    assert text.startswith("# Weekly update 2026-W50\n")
    assert text.count("Weekly update") == 1
    assert not any("code block" in n for n in notes)


def test_stray_code_block_inside_the_draft_is_left_out():
    draft = "# Weekly update 2026-W50\n\nSome words.\n\n```\n# Fake heading\nrm -rf nothing\n```\n\n## New\n- match on product tags (17f0b79)\n"
    text, notes = _fin(draft)
    assert "```" not in text and "Fake heading" not in text and "rm -rf" not in text
    assert "Some words." in text
    assert any("1 code block" in n for n in notes)


def test_text_before_the_title_stays_prose_under_the_title():
    text, _ = _fin("Intro words\n# Weekly update 2026-W50\n## New\n- match on product tags (17f0b79)\n")
    lines = text.splitlines()
    assert lines[0] == "# Weekly update 2026-W50"
    assert "Intro words" in lines[2]
    assert text.count("Weekly update") == 1
