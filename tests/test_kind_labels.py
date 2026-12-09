"""The finishing step drops a kind label the model repeats at the start of a bullet,
so a bullet under "## Docs" never reads "Docs: ..."."""

import pytest

from weekbrief import outline
from weekbrief.gitlog import Commit

C = [Commit("40db13c", "Priya", "2026-12-05", "feat(search): match on product tags"),
     Commit("e4e2579", "Dana", "2026-12-04", "docs: explain how to run the store locally"),
     Commit("5c9889a", "Priya", "2026-12-07", "test: cover empty-cart checkout"),
     Commit("ab37ce2", "Dana", "2026-12-08", "chore: update dependencies"),
     Commit("76b94c5", "Sam", "2026-12-06", "fix: order emails showed the wrong shipping date")]

LIVE_DRAFT = """## Weekly update 2026-W50

### Summary
- New: match on product tags (40db13c)
- Fixed: order emails showed the wrong shipping date (76b94c5)
- Docs: explain how to run the store locally (e4e2579)
- Tests: cover empty-cart checkout (5c9889a)
- Maintenance: update dependencies (ab37ce2)
"""


def test_live_draft_with_kind_prefixed_bullets_is_not_doubled():
    text, _ = outline.finalize_draft(LIVE_DRAFT, C, None, "2026-W50")
    assert "## Docs\n- explain how to run the store locally (e4e2579)" in text
    assert "## Tests\n- cover empty-cart checkout (5c9889a)" in text
    assert "## Maintenance\n- update dependencies (ab37ce2)" in text
    for head in ("New", "Fixed", "Docs", "Tests", "Maintenance"):
        assert f"- {head}:" not in text


@pytest.mark.parametrize("bullet, expected", [
    ("Docs: explain how to run the store locally", "explain how to run the store locally"),
    ("docs: explain how to run the store locally", "explain how to run the store locally"),
    ("DOCS : explain how to run the store locally", "explain how to run the store locally"),
    ("Docs: Docs: explain how to run the store locally", "explain how to run the store locally"),
    ("docs(readme): explain how to run the store locally", "explain how to run the store locally"),
    ("**Docs:** explain how to run the store locally", "explain how to run the store locally"),
    ("explain how to run the store locally", "explain how to run the store locally"),
    ("Document the docs: here", "Document the docs: here"),
])
def test_strip_leading_kind_label(bullet, expected):
    assert outline.strip_leading_kind_label(bullet) == expected


def test_bullet_that_is_only_a_label_falls_back_to_the_git_title():
    draft = "# Weekly update 2026-W50\n\n## Docs\n- Docs: (e4e2579)\n"
    text, _ = outline.finalize_draft(draft, C, None, "2026-W50")
    assert "## Docs\n- explain how to run the store locally (e4e2579)" in text


def test_model_wording_without_a_label_is_kept():
    draft = "# Weekly update 2026-W50\n\n## Docs\n- Local setup is now documented (e4e2579)\n"
    text, _ = outline.finalize_draft(draft, C, None, "2026-W50")
    assert "- Local setup is now documented (e4e2579)" in text
