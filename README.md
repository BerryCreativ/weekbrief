# weekbrief

weekbrief drafts a short weekly project update from a repository's git history. A person approves it before anything is written to disk.

It is a small program built on the OpenMinion 0.1 SDK to exercise a few of the runtime's building blocks in one realistic workflow: read-only tools, a write tool behind approval, a tool that rejects bad drafts so the model can correct itself, and a saved history the next run builds on.

Built by Berry Creative LLC. MIT licensed.

## What it does

1. `recent_commits` (read-only) lists the last week's commits grouped by kind (New, Fixed, Docs, ...): short id, date, kind, title, author. Merges are left out. It ends with a draft to start from, built from git, with the commits grouped and a "Since last week" line.
2. `previous_update` (read-only) returns last week's saved update, if there is one.
3. The configured provider drafts the update in markdown. Every bullet must end with a real commit id.
4. `save_update` (a write) checks the draft. It refuses drafts that do not start with a title, are too short or too long, cite no commit ids, or cite ids that are not in this week's history. Only ids the draft marks as ids count: in parentheses `(abc1234)`, in backticks, or at the start of a bullet followed by a dash. A number or word in ordinary prose such as "1234567 users" or "effaced" is not treated as a commit id, and a marked word with no digit in it, such as "(effaced)", is a word too unless it matches a commit from the week. Known limits: an all-digit number in a marked place, such as "(1234567)", is read as an id and refused if it is not a commit from the week; an invented id made only of letters a to f is not noticed. The refusal text says what to fix, and the provider tries again.
5. Before `save_update` runs, the runtime asks for approval. By default weekbrief first finishes the draft from git: it groups the commits under kind headings, adds any commit the draft left out, removes bullets that cite no commit from this week, leaves out code blocks the draft contains (a draft wrapped whole in one code fence is unwrapped), treats a heading such as "# New" at any level as a section rather than a second title, drops a kind label the model repeated at the start of a bullet ("Docs: explain ..." under `## Docs`, case-insensitive), and writes the "Since last week" line from the saved history. The person sees the finished text (and the draft as written, if it differs) and answers yes or no. Nothing is written without a yes. `--structure model` saves the draft as written instead.
6. The approved update is written to `UPDATES/<year>-W<week>.md` atomically.

## Install

```
python3.11 -m venv .venv
.venv/bin/pip install -e .
```

This installs `openminion==0.1.25`. Configure a provider once with OpenMinion's setup, for example a local Ollama model:

```
openminion setup --provider ollama --model <model> --no-chat
```

Any provider OpenMinion supports works, including a hosted one.

## Run

```
sh examples/make_sample_repo.sh /tmp/sample-shop      # a repository with a week of commits
python -m weekbrief --repo /tmp/sample-shop            # asks before saving
python -m weekbrief --repo /tmp/sample-shop --yes      # approve automatically (scripted runs)
```

Options: `--days` (window, default 7), `--label` (week label such as `2026-W50`), `--updates` (output folder, default `<repo>/UPDATES`), `--config` (path to an OpenMinion `agents.json`), `--session`, `--approval-log` (append every approval request as JSON), `--provider {ollama,cortensor,cortensor-portal}` (use that connection from the OpenMinion config for this run; see `docs/CORTENSOR.md`), `--structure {git,model}`, `--outline-only` (build the grouped update from git without calling a provider, show it, and ask before saving), `--max-attempts` (default 3; see below).

The week label is the ISO week of the day of the run unless `--label` is given: Dec 7 to 13, 2026 is `2026-W50`, and from Dec 14 it is `2026-W51`.

Run it again the next week against the same repository and the new update says what changed since the last one.

**Retry when the model skips the tools.** A small local model sometimes answers at the runtime's entry step with plain text instead of calling a tool. The runtime then ends the turn with its freshness-guard message, `Missing live-data evidence for a freshness-sensitive answer`, and no tool ran. When the run result is that message and the tool-call count is 0, weekbrief runs the model again in a fresh session, up to `--max-attempts` attempts in total (default 3), and prints one line per retry:

```
model answered without calling tools; retrying (2/3)
```

If every attempt is refused, weekbrief prints the refusal, says nothing was saved, and exits with 1. The guard itself is not changed, and neither is the model's temperature. `--max-attempts 1` turns the retry off.

## Tests

```
pip install -e '.[test]'
python -m pytest
```

94 tests, no provider needed. They cover the git reader (windows, merges, commit kinds, bad input), the update store (week labels, path safety, atomic writes, the draft checks and their messages, including prose that only looks like a commit id), the deterministic outline and finishing step, the three tools against a real temporary repository, the approval prompt, and the provider switch against a local stand-in for a Cortensor Router. The full run needs a configured provider, so it is exercised by the recorded runs in `docs/`.

## Layout

| Path | Purpose |
|---|---|
| `src/weekbrief/gitlog.py` | Read commits from git |
| `src/weekbrief/store.py` | Saved updates and the draft checks |
| `src/weekbrief/outline.py` | Deterministic draft: grouping by kind and the since-last-week line |
| `src/weekbrief/providers.py` | Provider switch (`--provider`) |
| `src/weekbrief/tools.py` | The three tools |
| `src/weekbrief/agent.py` | Agent set-up and instructions |
| `src/weekbrief/cli.py` | Command line and the approval prompt |
| `tests/` | Offline tests |
| `docs/` | Building blocks tested, what we learned, Cortensor integration status, recorded runs, demo shot list |
