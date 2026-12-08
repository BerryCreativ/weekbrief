# Demo video shot list (target 3:30, limit 5:00)

Screen recording with captions. A turn on a CPU-only machine takes minutes, so the model wait is cut with a visible "time passes" caption; show the real elapsed time on screen (`seconds=` line from the run log).

| # | Time | Screen | Caption |
|---|---|---|---|
| 1 | 0:00 | Title card | "weekbrief: a weekly update from git history, approved by a person. OpenMinion 0.1.25. Berry Creative LLC." |
| 2 | 0:08 | Terminal: `git log --oneline` of the sample repository | "Nine commits over three weeks. Two older commits are left out of the week." |
| 3 | 0:25 | Editor: `tools.py` | "Two read-only tools. One write tool, declared as a plain tool so the runtime asks before it runs." |
| 4 | 0:50 | Terminal: `python -m pytest tests/test_tools.py -v`, then `python examples/show_refusal.py /tmp/sample-shop`, which prints the refusal text `NOT SAVED: these commit ids are not in this week's history` | "The save tool checks the draft and returns the fix as its error. (Tested offline; the recorded run's first draft passed.)" |
| 5 | 1:30 | Terminal: `python -m weekbrief --repo /tmp/sample-shop --label 2026-W50 --config agents.json` (no `--yes`) | "A real model call through a local Ollama model." Show the tool calls scrolling by. |
| 6 | 2:00 | Terminal: approval prompt with the full draft, answer `y` | "Nothing is written until a person says yes." |
| 7 | 2:20 | `cat UPDATES/<label>.md` (the label printed by the run; `2026-W50` when recorded Dec 7 to 13, 2026, or whenever `--label 2026-W50` is passed) | "Every bullet cites a real commit id." |
| 8 | 2:40 | Run again on a second copy of the sample repository with `--outline-only` (no provider call) and answer `n` at the prompt, then `ls UPDATES` | "Say no and no file is written." |
| 9 | 3:00 | `python -m pytest` | "77 tests, no provider needed." |
| 10 | 3:15 | `docs/WHAT_WE_LEARNED.md` on screen | "What worked, what broke, and what we would change in OpenMinion." |
| 11 | 3:30 | End card: repository link | "MIT licensed. Berry Creative LLC." |

Week label: the default label is the ISO week of the recording day (Dec 7 to 13, 2026 is `2026-W50`; from Monday Dec 14 it is `2026-W51`). Passing `--label 2026-W50` as in shot 4 makes the file name the same on any day, so shots 4 and 7 match whenever the video is recorded. The sample repository dates its commits relative to the day it is created, so the commits inside the 7-day window can differ from the recorded runs if it is rebuilt later.

Recording notes: 1080p, captions burned in or as an .srt, no spoken script needed. Commit the video under `demo/` and link a commit-pinned raw URL; check it opens logged out.

