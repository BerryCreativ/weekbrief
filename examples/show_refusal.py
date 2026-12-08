"""Show what save_update says when a draft cites a commit that is not in the week.

    python examples/show_refusal.py /tmp/sample-shop

Nothing is written: the draft is refused and the text says how to fix it.
"""

import sys
import tempfile
from pathlib import Path

from weekbrief.tools import make_tools

repo = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
with tempfile.TemporaryDirectory() as updates:
    tools = {fn.__name__: fn for fn in make_tools(repo, Path(updates) / "UPDATES", label="2026-W50")}
    draft = "# Weekly update 2026-W50\n\n- Added a loyalty programme (9f3a1c2) and made checkout faster."
    print("Draft handed to save_update:\n")
    print(draft + "\n")
    print("save_update says:\n")
    print(tools["save_update"](draft))
    print("\nFiles written:", len(list(Path(updates).rglob("*.md"))))
